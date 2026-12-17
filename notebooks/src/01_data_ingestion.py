# %% [markdown]
# # 01 — Data Ingestion & Quality Profiling
#
# This notebook profiles the 10 raw mutual fund CSV datasets in `data/raw/`,
# checks for schema and data-quality anomalies, cross-checks AMFI scheme codes
# between `01_fund_master.csv` and `02_nav_history.csv`, and inspects the live
# AMFI NAV series fetched from `api.mfapi.in`.

# %%
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from IPython.display import Markdown, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
RAW_DIR = ROOT / "data" / "raw"

sns.set_theme(style="whitegrid")

# %% [markdown]
# ## 1. Inventory of the 10 Raw CSV Files

# %%
raw_files = sorted(
    p for p in RAW_DIR.glob("*.csv")
    if not p.name.startswith("nav_") and p.name != "live_nav_all.csv"
)

dfs = {p.name: pd.read_csv(p) for p in raw_files}

inventory = pd.DataFrame(
    [
        {
            "file": name,
            "rows": df.shape[0],
            "cols": df.shape[1],
            "columns": ", ".join(df.columns),
        }
        for name, df in dfs.items()
    ]
)
inventory

# %% [markdown]
# ## 2. Column Dtypes and Sample Rows

# %%
for name, df in dfs.items():
    print(f"=== {name} ({df.shape[0]} x {df.shape[1]}) ===")
    dtype_summary = pd.DataFrame({"dtype": df.dtypes.astype(str)})
    print(dtype_summary.T.to_string())
    display(df.head(3))

# %% [markdown]
# ## 3. Live Anomaly Table

# %%
positive_cols = [
    "nav",
    "aum_crore",
    "aum_lakh_crore",
    "amount_inr",
    "close_value",
    "market_value_cr",
    "current_price_inr",
]

anomaly_rows = []
for name, df in dfs.items():
    null_cols = df.isna().sum()
    null_summary = ", ".join(f"{c}: {int(v)}" for c, v in null_cols.items() if v > 0) or "None"
    dup_rows = int(df.duplicated().sum())

    text_cols = df.select_dtypes(include=["object", "string"]).columns
    date_text_cols = [c for c in text_cols if "date" in c.lower() or c.lower() == "month"]

    numeric_as_text = []
    for c in text_cols:
        if c in date_text_cols:
            continue
        non_null = df[c].dropna()
        if not non_null.empty and pd.to_numeric(non_null, errors="coerce").notna().mean() > 0.90:
            numeric_as_text.append(c)

    non_pos = []
    for c in positive_cols:
        if c in df.columns:
            vals = pd.to_numeric(df[c], errors="coerce")
            bad = int((vals <= 0).sum())
            if bad > 0:
                non_pos.append(f"{c}: {bad}")

    anomaly_rows.append(
        {
            "file": name,
            "nulls_gt_0": null_summary,
            "duplicate_rows": dup_rows,
            "date_cols_as_text": ", ".join(date_text_cols) or "None",
            "numeric_as_text": ", ".join(numeric_as_text) or "None",
            "non_positive_values": ", ".join(non_pos) or "None",
        }
    )

anomaly_df = pd.DataFrame(anomaly_rows)
anomaly_df

# %% [markdown]
# ## 4. Fund Master Distributions

# %%
fm_df = dfs["01_fund_master.csv"]
dist_cols = ["fund_house", "category", "sub_category", "risk_category"]

fig, axes = plt.subplots(2, 2, figsize=(13, 9))
for ax, col in zip(axes.flat, dist_cols):
    vc = fm_df[col].value_counts()
    print(f"\n--- {col} ---")
    print(vc.to_string())
    sns.barplot(x=vc.values, y=vc.index, ax=ax, color="#2b6cb0")
    ax.set_title(f"Fund Count by {col}")
    ax.set_xlabel("Schemes")
    ax.set_ylabel("")

plt.tight_layout()
plt.show()

# %% [markdown]
# ## 5. AMFI Code Cross-Check (`01_fund_master.csv` vs `02_nav_history.csv`)

# %%
nav_df = dfs["02_nav_history.csv"]
fm_codes = set(fm_df["amfi_code"].astype(str).str.strip())
nav_codes = set(nav_df["amfi_code"].astype(str).str.strip())

missing_in_nav = sorted(fm_codes - nav_codes)
missing_in_fm = sorted(nav_codes - fm_codes)

print(f"Fund master unique codes: {len(fm_codes)}")
print(f"NAV history unique codes: {len(nav_codes)}")
print(f"In fund_master but missing from nav_history ({len(missing_in_nav)}): {missing_in_nav}")
print(f"In nav_history but missing from fund_master ({len(missing_in_fm)}): {missing_in_fm}")

# %% [markdown]
# ## 6. Live AMFI NAV Check (`data/raw/live_nav_all.csv`)
#
# Note: Five of the original scheme codes had been renamed to "Large Cap" funds
# (HDFC Large Cap, SBI Large Cap, ICICI Prudential Large Cap, Axis Large Cap,
# Kotak Large Cap) and the codes were updated in `scripts/live_nav_fetch.py`.

# %%
live_df = pd.read_csv(RAW_DIR / "live_nav_all.csv")
live_df["date"] = pd.to_datetime(live_df["date"])
live_df = live_df.sort_values(["scheme_code", "date"])

live_summary = (
    live_df.groupby(["scheme_code", "scheme_name"], as_index=False)
    .agg(
        rows=("nav", "count"),
        start_date=("date", "min"),
        end_date=("date", "max"),
        latest_nav=("nav", "last"),
    )
)
live_summary["start_date"] = live_summary["start_date"].dt.strftime("%Y-%m-%d")
live_summary["end_date"] = live_summary["end_date"].dt.strftime("%Y-%m-%d")
display(live_summary)

live_pivot = live_df.pivot(index="date", columns="scheme_name", values="nav").dropna(how="all")
rebased = live_pivot.apply(lambda s: (s / s.dropna().iloc[0]) * 100.0)

fig, ax = plt.subplots(figsize=(12, 6))
rebased.plot(ax=ax, linewidth=1.4)
ax.set_title("Live AMFI NAV Series Rebased to 100")
ax.set_xlabel("Date")
ax.set_ylabel("Rebased NAV (Start = 100)")
ax.legend(loc="upper left", fontsize=8)
plt.tight_layout()
plt.show()

# %% [markdown]
# ## Takeaways

# %%
total_raw_rows = int(inventory["rows"].sum())
files_with_nulls = int((anomaly_df["nulls_gt_0"] != "None").sum())
total_dups = int(anomaly_df["duplicate_rows"].sum())
live_fund_count = int(live_summary["scheme_code"].nunique())

display(
    Markdown(
        f"""
- Loaded **{len(dfs)} raw CSV files** totaling **{total_raw_rows:,} rows** across all tables.
- Only **{files_with_nulls} file(s)** contain missing values, and total exact duplicate rows across all raw files is **{total_dups}**.
- All date/month columns in the raw CSVs are stored as text and require datetime parsing during cleaning.
- AMFI cross-check confirms **{len(fm_codes)} schemes** in `01_fund_master.csv` and **{len(nav_codes)} schemes** in `02_nav_history.csv` with **{len(missing_in_nav)}** missing from NAV history and **{len(missing_in_fm)}** missing from fund master.
- Live NAV snapshot (`live_nav_all.csv`) covers **{live_fund_count} Large Cap funds** fetched from `api.mfapi.in`.
"""
    )
)
