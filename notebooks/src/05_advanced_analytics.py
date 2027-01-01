# %% [markdown]
# # Advanced Mutual Fund Analytics
#
# Risk tail metrics (VaR/CVaR), rolling Sharpe stability, investor cohort & SIP continuity,
# risk-based fund recommendations, and portfolio concentration (HHI).

# %% [markdown]
# ## 1. Setup and Data Loading

# %%
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from IPython.display import Markdown, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
DATA_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid")

nav_raw = pd.read_csv(DATA_DIR / "02_nav_history.csv", parse_dates=["date"])
fund_master = pd.read_csv(DATA_DIR / "01_fund_master.csv")
scheme_perf = pd.read_csv(DATA_DIR / "07_scheme_performance.csv")
scorecard = pd.read_csv(DATA_DIR / "fund_scorecard.csv")
txns = pd.read_csv(DATA_DIR / "08_investor_transactions.csv", parse_dates=["transaction_date"])
holdings = pd.read_csv(DATA_DIR / "09_portfolio_holdings.csv")

nav_trading = nav_raw[nav_raw["is_filled"] == 0]
nav_wide = nav_trading.pivot(index="date", columns="amfi_code", values="nav").sort_index()
returns = nav_wide.pct_change().dropna()


def short_name(name: str) -> str:
    return name.split(" - ")[0].replace(" Fund", "")


print(f"Trading days: {len(returns)}, Schemes: {returns.shape[1]}")
print(f"Transactions: {len(txns):,}, Investors: {txns['investor_id'].nunique():,}")
print(f"Holdings rows: {len(holdings):,}, Equity funds: {holdings['amfi_code'].nunique()}")

# %% [markdown]
# ## 2. Historical VaR (95%) and CVaR

# %%
var_rows = []
for code in returns.columns:
    r = returns[code].dropna().to_numpy()
    var_95 = np.percentile(r, 5)
    cvar_95 = r[r <= var_95].mean()
    var_99 = np.percentile(r, 1)
    worst_day = r.min()
    var_rows.append(
        {
            "amfi_code": code,
            "n_days": len(r),
            "var_95_pct": round(var_95 * 100, 4),
            "cvar_95_pct": round(cvar_95 * 100, 4),
            "var_99_pct": round(var_99 * 100, 4),
            "worst_day_pct": round(worst_day * 100, 4),
        }
    )

var_df = pd.DataFrame(var_rows).merge(
    fund_master[["amfi_code", "scheme_name", "category"]],
    on="amfi_code",
    how="left",
)
var_df["var_rank"] = var_df["var_95_pct"].rank(ascending=True, method="min").astype(int)
var_cols = [
    "amfi_code",
    "scheme_name",
    "category",
    "n_days",
    "var_95_pct",
    "cvar_95_pct",
    "var_99_pct",
    "worst_day_pct",
    "var_rank",
]
var_df = var_df[var_cols].sort_values("var_rank").reset_index(drop=True)
var_df.to_csv(DATA_DIR / "var_cvar_report.csv", index=False)

print("Top 10 Highest-Risk Funds (most negative daily VaR 95%):")
print(var_df.head(10).to_string(index=False))

plot_var = var_df.sort_values("var_95_pct", ascending=True)
y_pos = np.arange(len(plot_var))
fig, ax = plt.subplots(figsize=(12, 11))
ax.barh(y_pos - 0.2, plot_var["var_95_pct"], height=0.4, label="VaR 95% (%)", color="steelblue")
ax.barh(y_pos + 0.2, plot_var["cvar_95_pct"], height=0.4, label="CVaR 95% (%)", color="indianred")
ax.set_yticks(y_pos)
ax.set_yticklabels([short_name(n) for n in plot_var["scheme_name"]], fontsize=8)
ax.invert_yaxis()
ax.set_xlabel("Daily Return (%)")
ax.set_title("Historical Daily VaR (95%) vs CVaR (95%) Across All 40 Schemes")
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# **Interpretation:** Historical 95% VaR represents the 5th percentile of daily returns—meaning
# on 95% of days the fund lost less than `|VaR|`. CVaR (Expected Shortfall) averages all daily
# losses at or beyond the VaR threshold, capturing tail severity.

# %% [markdown]
# ## 3. Rolling 90-Day Sharpe Ratio
#
# Computed using the formula with `Rf = 0`:
# `rolling_sharpe = returns.rolling(90).mean() / returns.rolling(90).std() * np.sqrt(252)`

# %%
rolling_sharpe = returns.rolling(90).mean() / returns.rolling(90).std() * np.sqrt(252)

top5_funds = scorecard.sort_values("rank").head(5)
key_codes = top5_funds["amfi_code"].tolist()
name_map = dict(zip(top5_funds["amfi_code"], top5_funds["scheme_name"].map(short_name)))

fig, ax = plt.subplots(figsize=(12, 6))
for code in key_codes:
    ax.plot(rolling_sharpe.index, rolling_sharpe[code], label=name_map[code], linewidth=1.4)

ax.axhline(0, color="black", linestyle="--", linewidth=1)
ax.set_title("Rolling 90-Day Sharpe Ratio (Rf = 0) — Top 5 Ranked Funds")
ax.set_xlabel("Date")
ax.set_ylabel("Annualized Rolling Sharpe")
ax.legend(loc="best", fontsize=9)
plt.tight_layout()
plt.savefig(REPORTS_DIR / "rolling_sharpe_chart.png", dpi=150)
plt.show()

sharpe_stats = []
for code in key_codes:
    s = rolling_sharpe[code].dropna()
    sharpe_stats.append(
        {
            "scheme_name": name_map[code],
            "mean_sharpe": round(s.mean(), 2),
            "min_sharpe": round(s.min(), 2),
            "max_sharpe": round(s.max(), 2),
            "pct_days_below_0": round((s < 0).mean() * 100, 2),
        }
    )

sharpe_stats_df = pd.DataFrame(sharpe_stats)
print("Rolling 90-Day Sharpe Summary (Top 5 Funds):")
print(sharpe_stats_df.to_string(index=False))

# %% [markdown]
# ## 4. Investor Cohort Analysis
#
# Each investor's cohort is assigned from the date of their first transaction (any type).
# Because the dataset spans 2024-01-01 to 2025-05-30, annual cohorts have only two groups
# (2024 with ~4,803 investors and 2025 with ~197 investors), so we also present half-year
# cohorts (`2024H1`, `2024H2`, `2025H1`) as a second view.

# %%
first_txn = txns.groupby("investor_id")["transaction_date"].min()
txns_cohort = txns.merge(first_txn.rename("first_txn_date"), on="investor_id", how="left")
txns_cohort["first_txn_year"] = txns_cohort["first_txn_date"].dt.year.astype(str)
txns_cohort["first_txn_half"] = (
    txns_cohort["first_txn_date"].dt.year.astype(str)
    + "H"
    + np.where(txns_cohort["first_txn_date"].dt.month <= 6, "1", "2")
)
txns_cohort = txns_cohort.merge(
    fund_master[["amfi_code", "scheme_name"]], on="amfi_code", how="left"
)


def summarize_cohorts(df: pd.DataFrame, cohort_col: str) -> pd.DataFrame:
    rows = []
    for cohort, grp in df.groupby(cohort_col):
        sip_rows = grp[grp["transaction_type"] == "SIP"]
        buy_rows = grp[grp["transaction_type"].isin(["SIP", "Lumpsum"])]
        fund_counts = buy_rows["scheme_name"].value_counts()
        top_fund = fund_counts.index[0] if not fund_counts.empty else "N/A"
        top_share = (fund_counts.iloc[0] / len(buy_rows) * 100) if len(buy_rows) else 0.0
        rows.append(
            {
                cohort_col: cohort,
                "n_investors": grp["investor_id"].nunique(),
                "avg_sip_inr": round(sip_rows["amount_inr"].mean(), 2),
                "total_invested_inr": round(buy_rows["amount_inr"].sum(), 2),
                "top_fund_preference": top_fund,
                "top_fund_share_pct": round(top_share, 2),
            }
        )
    return pd.DataFrame(rows).sort_values(cohort_col).reset_index(drop=True)


annual_cohorts = summarize_cohorts(txns_cohort, "first_txn_year")
half_cohorts = summarize_cohorts(txns_cohort, "first_txn_half")

annual_cohorts.to_csv(DATA_DIR / "cohort_analysis.csv", index=False)

print("Annual Cohorts:")
print(annual_cohorts.to_string(index=False))
print("\nHalf-Year Cohorts:")
print(half_cohorts.to_string(index=False))

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
x = np.arange(len(half_cohorts))
width = 0.35

axes[0].bar(x - width / 2, half_cohorts["n_investors"], width, label="Investors", color="steelblue")
ax0_twin = axes[0].twinx()
ax0_twin.bar(
    x + width / 2,
    half_cohorts["total_invested_inr"] / 1e7,
    width,
    label="Total Invested (Cr)",
    color="darkorange",
)
axes[0].set_xticks(x)
axes[0].set_xticklabels(half_cohorts["first_txn_half"])
axes[0].set_ylabel("Number of Investors")
ax0_twin.set_ylabel("Total Invested (INR Cr)")
axes[0].set_title("Half-Year Cohorts: Investors & Total Invested")
h1, l1 = axes[0].get_legend_handles_labels()
h2, l2 = ax0_twin.get_legend_handles_labels()
axes[0].legend(h1 + h2, l1 + l2, loc="upper right")

axes[1].bar(half_cohorts["first_txn_half"], half_cohorts["avg_sip_inr"], color="seagreen", width=0.45)
axes[1].set_title("Half-Year Cohorts: Average SIP Amount (INR)")
axes[1].set_ylabel("Avg SIP (INR)")
axes[1].set_xlabel("Cohort")

plt.tight_layout()
plt.show()

# %% [markdown]
# ## 5. SIP Continuity Analysis

# %%
sip = txns[txns["transaction_type"] == "SIP"].copy()
sip_counts = sip.groupby("investor_id").size()
eligible_ids = sip_counts[sip_counts >= 6].index

sip_elig = sip[sip["investor_id"].isin(eligible_ids)].sort_values(
    ["investor_id", "transaction_date"]
)
sip_elig["gap_days"] = sip_elig.groupby("investor_id")["transaction_date"].diff().dt.days
n_zero_gaps = int((sip_elig["gap_days"] == 0).sum())

sip_summary = (
    sip_elig.groupby("investor_id")
    .agg(n_sips=("transaction_date", "count"), avg_gap_days=("gap_days", "mean"))
    .reset_index()
)
sip_summary["at_risk"] = sip_summary["avg_gap_days"] > 35
sip_summary.to_csv(DATA_DIR / "sip_continuity.csv", index=False)

inv_attrs = txns.groupby("investor_id")[["age_group", "city_tier"]].first().reset_index()
sip_demo = sip_summary.merge(inv_attrs, on="investor_id", how="left")

n_elig = len(sip_summary)
n_risk = int(sip_summary["at_risk"].sum())
pct_risk = n_risk / n_elig * 100
median_gap = sip_summary["avg_gap_days"].median()

print(f"Eligible SIP investors (>=6 SIPs): {n_elig:,}")
print(f"Same-day duplicate SIP gaps (0 days): {n_zero_gaps:,}")
print(f"At risk (avg_gap_days > 35): {n_risk:,} ({pct_risk:.2f}%)")

fig, ax = plt.subplots(figsize=(10, 4.5))
ax.hist(sip_summary["avg_gap_days"], bins=35, color="steelblue", edgecolor="white")
ax.axvline(35, color="crimson", linestyle="--", linewidth=1.8, label="35-day threshold")
ax.set_title("Distribution of Average Gap Between Consecutive SIPs")
ax.set_xlabel("Average Gap (days)")
ax.set_ylabel("Investors")
ax.legend()
plt.tight_layout()
plt.show()

print("\nAt-Risk Share by Age Group:")
print(
    sip_demo.groupby("age_group")["at_risk"]
    .agg(investors="count", at_risk_pct=lambda s: round(s.mean() * 100, 2))
    .to_string()
)

print("\nAt-Risk Share by City Tier:")
print(
    sip_demo.groupby("city_tier")["at_risk"]
    .agg(investors="count", at_risk_pct=lambda s: round(s.mean() * 100, 2))
    .to_string()
)

thresholds = [35, 45, 60, 75, 90]
sens_df = pd.DataFrame(
    {
        "threshold_days": thresholds,
        "at_risk_investors": [int((sip_summary["avg_gap_days"] > t).sum()) for t in thresholds],
        "at_risk_pct": [round((sip_summary["avg_gap_days"] > t).mean() * 100, 2) for t in thresholds],
    }
)
print("\nThreshold Sensitivity Table:")
print(sens_df.to_string(index=False))

display(
    Markdown(
        f"> **Caveat on SIP Frequency:** The median average gap between SIP transactions is "
        f"**{median_gap:.1f} days** (far above 30 days). This indicates that SIP dates in this "
        f"dataset are not strictly monthly, so **{pct_risk:.1f}%** of eligible investors are "
        f"flagged under the 35-day rule—making that threshold non-discriminating here."
    )
)

# %% [markdown]
# ## 6. Fund Recommender

# %%
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from recommender import recommend

for risk_level in ["Low", "Moderate", "High"]:
    print(f"\n--- Top 3 Recommendations: {risk_level} Risk Appetite ---")
    print(recommend(risk_level, top_n=3).to_string(index=False))

# %% [markdown]
# ## 7. Portfolio Sector and Stock Concentration (HHI)
#
# Herfindahl-Hirschman Index (HHI) is computed on percentage weights (0–10,000 scale) and
# normalized (0–1 scale). As a rule of thumb, we use standard antitrust-guideline bands:
# `< 1500` Unconcentrated, `1500–2500` Moderate, `> 2500` Concentrated.

# %%
sector_weights = (
    holdings.groupby(["amfi_code", "sector"], as_index=False)["weight_pct"].sum()
)

hhi_sector = (
    sector_weights.assign(w2=lambda d: d["weight_pct"] ** 2)
    .groupby("amfi_code")
    .agg(n_sectors=("sector", "nunique"), hhi_sector=("w2", "sum"))
    .reset_index()
)
hhi_sector["hhi_sector_norm"] = hhi_sector["hhi_sector"] / 10000.0

top_sector_df = (
    sector_weights.sort_values(["amfi_code", "weight_pct"], ascending=[True, False])
    .groupby("amfi_code", as_index=False)
    .first()
    .rename(columns={"sector": "top_sector", "weight_pct": "top_sector_weight"})
)

hhi_stock = (
    holdings.assign(w2=lambda d: d["weight_pct"] ** 2)
    .groupby("amfi_code", as_index=False)["w2"]
    .sum()
    .rename(columns={"w2": "hhi_stock"})
)


def hhi_band(val: float) -> str:
    if val < 1500:
        return "Unconcentrated"
    if val <= 2500:
        return "Moderate"
    return "Concentrated"


hhi_df = (
    hhi_sector.merge(top_sector_df, on="amfi_code", how="left")
    .merge(hhi_stock, on="amfi_code", how="left")
    .merge(fund_master[["amfi_code", "scheme_name"]], on="amfi_code", how="left")
)
hhi_df["band"] = hhi_df["hhi_sector"].map(hhi_band)
hhi_cols = [
    "amfi_code",
    "scheme_name",
    "n_sectors",
    "top_sector",
    "top_sector_weight",
    "hhi_sector",
    "hhi_sector_norm",
    "hhi_stock",
    "band",
]
hhi_df = hhi_df[hhi_cols].sort_values("hhi_sector", ascending=False).reset_index(drop=True)
for col in ["top_sector_weight", "hhi_sector", "hhi_stock"]:
    hhi_df[col] = hhi_df[col].round(2)
hhi_df["hhi_sector_norm"] = hhi_df["hhi_sector_norm"].round(4)

hhi_df.to_csv(DATA_DIR / "sector_hhi.csv", index=False)

print(hhi_df.drop(columns=["amfi_code"]).to_string(index=False))

fig, ax = plt.subplots(figsize=(11, 10))
ax.barh(hhi_df["scheme_name"].map(short_name), hhi_df["hhi_sector"], color="teal")
ax.axvline(1500, color="orange", linestyle="--", linewidth=1.5, label="1500 (Moderate)")
ax.axvline(2500, color="crimson", linestyle="--", linewidth=1.5, label="2500 (Concentrated)")
ax.invert_yaxis()
ax.set_xlabel("Sector HHI (0–10,000)")
ax.set_title("Equity Fund Sector Concentration (HHI)")
ax.legend()
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 8. Five Advanced Insights

# %%
worst_var_row = var_df.iloc[0]
top_cohort_row = half_cohorts.sort_values("total_invested_inr", ascending=False).iloc[0]
pct_risk_90 = sens_df.loc[sens_df["threshold_days"] == 90, "at_risk_pct"].iloc[0]
most_conc = hhi_df.iloc[0]
least_conc = hhi_df.iloc[-1]
most_stable = sharpe_stats_df.sort_values("pct_days_below_0").iloc[0]
risk_ret = var_df.merge(scorecard[["amfi_code", "cagr_3yr_pct"]], on="amfi_code", how="inner")
var_cagr_corr = risk_ret["var_95_pct"].corr(risk_ret["cagr_3yr_pct"])

insights_md = f"""
1. **Highest Tail Risk (VaR/CVaR):** `{worst_var_row['scheme_name']}` has the worst daily 95% VaR at **{worst_var_row['var_95_pct']:.2f}%** (CVaR **{worst_var_row['cvar_95_pct']:.2f}%**, worst day **{worst_var_row['worst_day_pct']:.2f}%**).
2. **Top Investing Cohort:** Half-year cohort **{top_cohort_row['first_txn_half']}** invested the most at **INR {top_cohort_row['total_invested_inr']:,.0f}** across **{top_cohort_row['n_investors']:,}** investors, with `{top_cohort_row['top_fund_preference']}` as its top fund (**{top_cohort_row['top_fund_share_pct']:.2f}%** of buy transactions).
3. **SIP Continuity & Threshold Sensitivity:** Under the 35-day rule, **{pct_risk:.2f}%** of eligible investors are flagged at risk because the median average gap is **{median_gap:.1f} days**; raising the threshold to 90 days reduces the flagged share to **{pct_risk_90:.2f}%**.
4. **Portfolio Concentration Extremes:** `{most_conc['scheme_name']}` is the most sector-concentrated (**HHI {most_conc['hhi_sector']:.1f}**, {most_conc['band']}, top sector `{most_conc['top_sector']}` at **{most_conc['top_sector_weight']:.1f}%**), whereas `{least_conc['scheme_name']}` is the least concentrated (**HHI {least_conc['hhi_sector']:.1f}**, {least_conc['band']}).
5. **Rolling Sharpe Stability & Risk-Return Link:** Among the top 5 ranked funds, `{most_stable['scheme_name']}` spent the fewest days below zero rolling Sharpe (**{most_stable['pct_days_below_0']:.2f}%**, mean **{most_stable['mean_sharpe']:.2f}**). Across all funds, daily 95% VaR and 3-year CAGR show a correlation of **{var_cagr_corr:.2f}**.
"""
display(Markdown(insights_md))

# %% [markdown]
# ## Caveats
#
# The underlying fund NAV series behave unlike real-world markets (NAVs are simulated forward from real anchors
# with near-zero beta to benchmark indices). Consequently, all VaR, CVaR, rolling Sharpe, and
# risk-return statistics reported here describe this dataset only and should not be generalized
# to live market behavior.
