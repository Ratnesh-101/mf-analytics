# %% [markdown]
# # 02 — Data Cleaning & Validation
#
# This notebook compares `data/raw/` and `data/processed/` across each cleaning
# rule, visualizes key transformations (calendar forward-fill on NAVs and
# expense ratio distribution), displays `reports/cleaning_log.md`, and runs
# automated validation assertions.

# %%
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from IPython.display import Markdown, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"

sns.set_theme(style="whitegrid")

# %% [markdown]
# ## (a) NAV History Cleaning & Calendar Forward-Fill

# %%
nav_raw = pd.read_csv(RAW_DIR / "02_nav_history.csv")
nav_clean = pd.read_csv(PROCESSED_DIR / "02_nav_history.csv")

filled_count = int((nav_clean["is_filled"] == 1).sum())
print(f"NAV raw rows: {len(nav_raw):,}")
print(f"NAV cleaned rows: {len(nav_clean):,}")
print(f"Forward-filled weekend/holiday rows (is_filled == 1): {filled_count:,}")

sample_code = int(nav_clean["amfi_code"].iloc[0])
sample_nav = nav_clean[nav_clean["amfi_code"] == sample_code].copy()
sample_nav["date"] = pd.to_datetime(sample_nav["date"])
cutoff = sample_nav["date"].max() - pd.Timedelta(days=90)
sample_90 = sample_nav[sample_nav["date"] >= cutoff].sort_values("date")

trading_pts = sample_90[sample_90["is_filled"] == 0]
filled_pts = sample_90[sample_90["is_filled"] == 1]

fig, ax = plt.subplots(figsize=(12, 4.5))
ax.plot(sample_90["date"], sample_90["nav"], color="#2b6cb0", linewidth=1.3, label="NAV series")
ax.scatter(
    trading_pts["date"],
    trading_pts["nav"],
    color="#2b6cb0",
    s=18,
    label="Trading day (is_filled=0)",
)
ax.scatter(
    filled_pts["date"],
    filled_pts["nav"],
    facecolors="none",
    edgecolors="#e53e3e",
    s=36,
    linewidths=1.2,
    label="Filled weekend/holiday (is_filled=1)",
)
ax.set_title(f"AMFI {sample_code} — Last 90 Calendar Days (Trading vs Forward-Filled)")
ax.set_xlabel("Date")
ax.set_ylabel("NAV")
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# ## (b) Investor Transactions Cleaning

# %%
tx_raw = pd.read_csv(RAW_DIR / "08_investor_transactions.csv")
tx_clean = pd.read_csv(PROCESSED_DIR / "08_investor_transactions.csv")

print("Transaction type (raw):")
print(tx_raw["transaction_type"].value_counts(dropna=False).to_string())
print("\nTransaction type (cleaned):")
print(tx_clean["transaction_type"].value_counts(dropna=False).to_string())

print("\nKYC status (raw):")
print(tx_raw["kyc_status"].value_counts(dropna=False).to_string())
print("\nKYC status (cleaned):")
print(tx_clean["kyc_status"].value_counts(dropna=False).to_string())

print(f"\namount_inr <= 0 (raw): {int((pd.to_numeric(tx_raw['amount_inr'], errors='coerce') <= 0).sum())}")
print(f"amount_inr <= 0 (cleaned): {int((tx_clean['amount_inr'] <= 0).sum())}")
print(f"transaction_date dtype (raw): {tx_raw['transaction_date'].dtype}")
print(f"transaction_date dtype (cleaned, parsed): {pd.to_datetime(tx_clean['transaction_date']).dtype}")

# %% [markdown]
# ## (c) Scheme Performance Expense Ratio & Anomaly Flags

# %%
perf_clean = pd.read_csv(PROCESSED_DIR / "07_scheme_performance.csv")

fig, ax = plt.subplots(figsize=(9, 4.5))
sns.histplot(perf_clean["expense_ratio_pct"], bins=15, kde=True, ax=ax, color="#2f855a")
ax.axvline(0.1, color="#c53030", linestyle="--", linewidth=1.2, label="Lower bound (0.1%)")
ax.axvline(2.5, color="#c53030", linestyle="--", linewidth=1.2, label="Upper bound (2.5%)")
ax.set_title("Expense Ratio Distribution (0.1% - 2.5% Expected Band)")
ax.set_xlabel("Expense Ratio (%)")
ax.set_ylabel("Fund Count")
ax.legend()
plt.tight_layout()
plt.show()

flag_summary = perf_clean["anomaly_flags"].astype("object").fillna("").replace("", "None").value_counts()
print("Anomaly flags summary:")
print(flag_summary.to_string())

# %% [markdown]
# ## (d) Month Column Normalization to First-of-Month

# %%
month_files = [
    "04_monthly_sip_inflows.csv",
    "05_category_inflows.csv",
    "06_industry_folio_count.csv",
]

for fname in month_files:
    raw_m = pd.read_csv(RAW_DIR / fname)["month"].head(3).tolist()
    clean_m = pd.read_csv(PROCESSED_DIR / fname)["month"].head(3).tolist()
    print(f"{fname}: raw={raw_m} -> cleaned={clean_m}")

# %% [markdown]
# ## (e) Cleaning Log (`reports/cleaning_log.md`)

# %%
cleaning_log_text = (REPORTS_DIR / "cleaning_log.md").read_text(encoding="utf-8")
display(Markdown(cleaning_log_text))

# %% [markdown]
# ## Validation Assertions

# %%
assert (nav_clean["nav"] > 0).all(), "Found NAV <= 0 in cleaned NAV history!"
assert nav_clean.duplicated(subset=["amfi_code", "date"]).sum() == 0, "Duplicate (amfi_code, date) found!"
assert len(nav_clean) >= len(nav_raw), "Cleaned NAV row count is smaller than raw!"
assert set(tx_clean["transaction_type"].unique()).issubset({"SIP", "Lumpsum", "Redemption"}), (
    f"Unexpected transaction_type values: {set(tx_clean['transaction_type'].unique())}"
)
print("All data cleaning validation assertions PASSED.")

# %% [markdown]
# ## Takeaways

# %%
er_out_of_band = int(((perf_clean["expense_ratio_pct"] < 0.1) | (perf_clean["expense_ratio_pct"] > 2.5)).sum())
display(
    Markdown(
        f"""
- `02_nav_history.csv` expanded from **{len(nav_raw):,}** trading-day rows to **{len(nav_clean):,}** calendar-day rows by forward-filling **{filled_count:,}** weekend/holiday entries.
- `08_investor_transactions.csv` retained **{len(tx_clean):,}** valid rows with all `amount_inr > 0` and standardized `transaction_type` and `kyc_status` labels.
- `07_scheme_performance.csv` has **{er_out_of_band}** schemes outside the `0.1% - 2.5%` expense ratio band.
- All month columns across SIP inflows, category inflows, and industry folios are normalized to `YYYY-MM-01` format.
"""
    )
)
