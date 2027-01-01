# %% [markdown]
# # Mutual Fund Performance Analytics
#
# End-to-end performance, risk, attribution, drawdown, scorecard, and benchmark analysis across 40 Indian mutual funds (34 Equity, 6 Debt).

# %%
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from IPython.display import Markdown, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 120

# %% [markdown]
# ## 1. Setup & Load Data

# %%
fund_master = pd.read_csv(PROCESSED_DIR / "01_fund_master.csv")
nav_raw = pd.read_csv(PROCESSED_DIR / "02_nav_history.csv", parse_dates=["date"])
scheme_perf = pd.read_csv(PROCESSED_DIR / "07_scheme_performance.csv")
bench_raw = pd.read_csv(PROCESSED_DIR / "10_benchmark_indices.csv", parse_dates=["date"])

# Use only actual trading days (is_filled == 0) for all return math
nav_trading = nav_raw[nav_raw["is_filled"] == 0].copy()
nav = (
    nav_trading.pivot(index="date", columns="amfi_code", values="nav")
    .sort_index()
)

benchmarks = (
    bench_raw.pivot(index="date", columns="index_name", values="close_value")
    .sort_index()
)

label_map = fund_master.set_index("amfi_code")["scheme_name"].to_dict()
cat_map = fund_master.set_index("amfi_code")["category"].to_dict()
house_map = fund_master.set_index("amfi_code")["fund_house"].to_dict()
exp_map = fund_master.set_index("amfi_code")["expense_ratio_pct"].to_dict()

print(f"NAV shape: {nav.shape} | Date range: {nav.index.min().date()} to {nav.index.max().date()}")
print(f"Categories: {fund_master['category'].value_counts().to_dict()}")
print(f"Benchmarks available: {list(benchmarks.columns)}")

# %% [markdown]
# ## 2. Daily Returns & Distribution Validation

# %%
daily_returns = nav.pct_change().dropna(how="all")

pooled_returns = daily_returns.stack()
print("Pooled daily returns summary:")
print(pooled_returns.describe().round(6).to_string())

extreme_days = int((daily_returns.abs() > 0.10).sum().sum())
print(f"\nCount of |daily return| > 10% across all fund-days: {extreme_days}")

per_fund_stats = pd.DataFrame({
    "amfi_code": daily_returns.columns,
    "scheme_name": [label_map[c] for c in daily_returns.columns],
    "category": [cat_map[c] for c in daily_returns.columns],
    "mean": daily_returns.mean().values,
    "std": daily_returns.std(ddof=1).values,
    "min": daily_returns.min().values,
    "max": daily_returns.max().values,
}).sort_values("std", ascending=False)

print("\nPer-fund daily return statistics (top 10 by std):")
print(per_fund_stats.head(10).round(5).to_string(index=False))

# %%
fig, ax = plt.subplots(figsize=(10, 5))
sns.histplot(pooled_returns, bins=100, stat="density", color="steelblue", alpha=0.6, ax=ax, label="Pooled daily returns")

mu, sigma = pooled_returns.mean(), pooled_returns.std(ddof=1)
x_grid = np.linspace(pooled_returns.min(), pooled_returns.max(), 400)
ax.plot(x_grid, stats.norm.pdf(x_grid, mu, sigma), color="crimson", lw=2, label=f"Normal($\\mu$={mu:.5f}, $\\sigma$={sigma:.4f})")

ax.set_title("Pooled Daily Returns Distribution vs Normal Curve")
ax.set_xlabel("Daily Return")
ax.set_ylabel("Density")
ax.legend()
plt.tight_layout()
plt.show()

# %%
sorted_codes = per_fund_stats["amfi_code"].tolist()
sorted_labels = [label_map[c] for c in sorted_codes]

fig, ax = plt.subplots(figsize=(11, 12))
ax.boxplot(
    [daily_returns[c].dropna().values for c in sorted_codes[::-1]],
    orientation="horizontal",
    tick_labels=sorted_labels[::-1],
    flierprops={"marker": ".", "markersize": 3, "alpha": 0.4},
)
ax.axvline(0, color="grey", linestyle="--", linewidth=0.8)
ax.set_title("Per-Fund Daily Returns (Sorted by Std Dev)")
ax.set_xlabel("Daily Return")
plt.tight_layout()
plt.show()

# %% [markdown]
# The daily return distribution looks reasonable and clean: pooled returns span roughly -5.8% to +6.5% with zero days exceeding +/-10%, and Equity funds exhibit visibly wider dispersion than Debt funds.

# %% [markdown]
# ## 3. CAGR (1yr / 3yr / 5yr & Since Start)
#
# CAGR is annualised on a trading-day basis: (end/start) ** (252 / n_trading_days) - 1, with 252 trading days per year.
# Note: The available NAV history spans roughly 4.4 years (2022-01-03 to 2026-05-29), so a 5-year CAGR is **not computable** (`NaN`). We also compute `cagr_since_start_pct` over the full available period (~4.4 years), which is **not** a 5-year figure.

# %%
end_date = nav.index.max()
start_date = nav.index.min()
full_years = (end_date - start_date).days / 365.25


def compute_cagr(nav_df: pd.DataFrame, years: int) -> pd.Series:
    n_days = 252 * years
    if len(nav_df) - 1 < n_days:
        return pd.Series(np.nan, index=nav_df.columns)
    nav_start = nav_df.iloc[-1 - n_days]
    nav_end = nav_df.iloc[-1]
    return (nav_end / nav_start) ** (252 / n_days) - 1.0


cagr_1yr = compute_cagr(nav, 1) * 100
cagr_3yr = compute_cagr(nav, 3) * 100
cagr_5yr = compute_cagr(nav, 5) * 100
n_trading_days = len(nav) - 1
cagr_since_start = ((nav.iloc[-1] / nav.iloc[0]) ** (252 / n_trading_days) - 1.0) * 100

cagr_table = pd.DataFrame({
    "amfi_code": nav.columns,
    "scheme_name": [label_map[c] for c in nav.columns],
    "category": [cat_map[c] for c in nav.columns],
    "cagr_1yr_pct": cagr_1yr.values,
    "cagr_3yr_pct": cagr_3yr.values,
    "cagr_5yr_pct": cagr_5yr.values,
    "cagr_since_start_pct": cagr_since_start.values,
}).sort_values("cagr_3yr_pct", ascending=False)

print(f"CAGR Comparison (since_start = {start_date.date()} to {end_date.date()}, {full_years:.2f} yrs, NOT a 5yr figure):")
print(cagr_table.round(3).to_string(index=False))

# %%
perf_comp = cagr_table[["amfi_code", "scheme_name", "category", "cagr_1yr_pct", "cagr_3yr_pct"]].merge(
    scheme_perf[["amfi_code", "return_1yr_pct", "return_3yr_pct"]],
    on="amfi_code",
    how="left",
)
perf_comp["diff_1yr_pct"] = perf_comp["cagr_1yr_pct"] - perf_comp["return_1yr_pct"]
perf_comp["diff_3yr_pct"] = perf_comp["cagr_3yr_pct"] - perf_comp["return_3yr_pct"]

spearman_3yr_corr, spearman_3yr_p = stats.spearmanr(perf_comp["cagr_3yr_pct"], perf_comp["return_3yr_pct"])
mad_3yr = perf_comp["diff_3yr_pct"].abs().mean()
mad_1yr = perf_comp["diff_1yr_pct"].abs().mean()

print(f"3yr Spearman correlation (computed vs reported): r = {spearman_3yr_corr:.4f} (p = {spearman_3yr_p:.4g})")
print(f"Mean absolute difference - 1yr: {mad_1yr:.3f}% | 3yr: {mad_3yr:.3f}%")
print(perf_comp.round(3).to_string(index=False))

# %% [markdown]
# **Note on Computed vs Reported Returns:** Substantial differences exist between the computed 1yr/3yr CAGRs and the reported `return_1yr_pct` / `return_3yr_pct` values. The computed figures are derived directly from `02_nav_history.csv`, whereas the reported figures come from `07_scheme_performance.csv` (likely captured at a different snapshot or methodology); neither source is assumed to be the single ground truth here.

# %% [markdown]
# ## 4. Sharpe Ratio

# %%
RF_ANNUAL = 0.065
RF_DAILY = RF_ANNUAL / 252.0

excess_daily = daily_returns - RF_DAILY
sharpe_series = (excess_daily.mean() / daily_returns.std(ddof=1)) * np.sqrt(252)

sharpe_df = pd.DataFrame({
    "amfi_code": sharpe_series.index,
    "scheme_name": [label_map[c] for c in sharpe_series.index],
    "category": [cat_map[c] for c in sharpe_series.index],
    "sharpe": sharpe_series.values,
})
sharpe_df["sharpe_rank"] = sharpe_df["sharpe"].rank(ascending=False, method="min").astype(int)
sharpe_df = sharpe_df.sort_values("sharpe", ascending=False)

print(sharpe_df.round(3).to_string(index=False))

# %%
palette = {"Equity": "steelblue", "Debt": "darkorange"}
fig, ax = plt.subplots(figsize=(11, 11))
sns.barplot(
    data=sharpe_df,
    x="sharpe",
    y="scheme_name",
    hue="category",
    palette=palette,
    dodge=False,
    ax=ax,
)
ax.axvline(0, color="grey", linestyle="--", linewidth=0.8)
ax.set_title("Sharpe Ratio Across All 40 Funds (Rf = 6.5% Annual)")
ax.set_xlabel("Annualized Sharpe Ratio")
ax.set_ylabel("")
ax.legend(title="Category")
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 5. Sortino Ratio

# %%
downside_std = daily_returns.apply(lambda s: s[s < 0].std(ddof=1))
sortino_series = (excess_daily.mean() / downside_std) * np.sqrt(252)

risk_adj_df = sharpe_df.merge(
    pd.DataFrame({
        "amfi_code": sortino_series.index,
        "sortino": sortino_series.values,
    }),
    on="amfi_code",
)
risk_adj_df["sortino_rank"] = risk_adj_df["sortino"].rank(ascending=False, method="min").astype(int)

print(risk_adj_df.sort_values("sortino", ascending=False).round(3).to_string(index=False))

# %%
fig, ax = plt.subplots(figsize=(8, 6))
sns.scatterplot(
    data=risk_adj_df,
    x="sharpe",
    y="sortino",
    hue="category",
    palette=palette,
    s=70,
    ax=ax,
)
ax.set_title("Sharpe Ratio vs Sortino Ratio")
ax.set_xlabel("Sharpe Ratio")
ax.set_ylabel("Sortino Ratio")
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 6. Alpha & Beta (OLS vs NIFTY100)
#
# Note: Debt funds are regressed against an equity index (`NIFTY100`), so they are expected to exhibit very low $R^2$ values and weak linear fit.

# %%
nifty100_ret = benchmarks["NIFTY100"].pct_change().dropna()
common_dates = daily_returns.index.intersection(nifty100_ret.index)

alpha_beta_rows = []
x_mkt = nifty100_ret.loc[common_dates].values

for code in daily_returns.columns:
    y_fund = daily_returns.loc[common_dates, code].values
    res = stats.linregress(x=x_mkt, y=y_fund)
    alpha_beta_rows.append({
        "amfi_code": code,
        "scheme_name": label_map[code],
        "category": cat_map[code],
        "alpha_daily": res.intercept,
        "alpha_annual_pct": res.intercept * 252 * 100,
        "beta": res.slope,
        "r_squared": res.rvalue ** 2,
        "p_value": res.pvalue,
        "std_err": res.stderr,
    })

alpha_beta_df = pd.DataFrame(alpha_beta_rows).sort_values("alpha_annual_pct", ascending=False)
alpha_beta_df.to_csv(PROCESSED_DIR / "alpha_beta.csv", index=False)

print(alpha_beta_df.round(4).to_string(index=False))

# %%
fig, ax = plt.subplots(figsize=(8, 6))
sns.scatterplot(
    data=alpha_beta_df,
    x="beta",
    y="alpha_annual_pct",
    hue="category",
    palette=palette,
    s=70,
    ax=ax,
)
ax.axhline(0, color="grey", linestyle="--", linewidth=0.8)
ax.set_title("Annualized Alpha (%) vs Beta (vs NIFTY100)")
ax.set_xlabel("Beta")
ax.set_ylabel("Annualized Alpha (%)")
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 7. Maximum Drawdown & Recovery

# %%
drawdown_df = nav / nav.cummax() - 1.0

dd_rows = []
for code in nav.columns:
    series_nav = nav[code]
    series_dd = drawdown_df[code]
    running_max = series_nav.cummax()

    trough_date = series_dd.idxmin()
    max_dd_pct = series_dd.loc[trough_date] * 100.0

    peak_val = running_max.loc[trough_date]
    peak_candidates = series_nav.loc[:trough_date]
    peak_date = peak_candidates[peak_candidates == peak_val].index[-1]

    after_trough = series_nav.loc[trough_date:].iloc[1:]
    recovered = after_trough[after_trough >= peak_val]
    recovery_date = recovered.index[0] if len(recovered) > 0 else pd.NaT

    dd_rows.append({
        "amfi_code": code,
        "scheme_name": label_map[code],
        "category": cat_map[code],
        "max_drawdown_pct": max_dd_pct,
        "peak_date": peak_date.date(),
        "trough_date": trough_date.date(),
        "recovery_date": recovery_date.date() if pd.notna(recovery_date) else np.nan,
    })

dd_summary = pd.DataFrame(dd_rows).sort_values("max_drawdown_pct", ascending=True)
print("Maximum Drawdown Summary (sorted by deepest):")
print(dd_summary.round(3).to_string(index=False))

# %%
deepest_5 = dd_summary.head(5)["amfi_code"].tolist()

fig, ax = plt.subplots(figsize=(11, 5.5))
for code in deepest_5:
    ax.plot(drawdown_df.index, drawdown_df[code] * 100, label=label_map[code], linewidth=1.4)

ax.set_title("Drawdown Trajectory — 5 Deepest Funds")
ax.set_xlabel("Date")
ax.set_ylabel("Drawdown (%)")
ax.legend(fontsize=8, loc="lower left")
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 8. Fund Scorecard (0–100)
#
# Note: This ranking evaluates all 40 funds (34 Equity and 6 Debt) on the same unified scale, so Debt funds are directly compared against Equity funds on 3yr return, Sharpe, Alpha, expense ratio, and drawdown.

# %%
scorecard = (
    cagr_table[["amfi_code", "scheme_name", "category", "cagr_3yr_pct"]]
    .merge(risk_adj_df[["amfi_code", "sharpe", "sortino"]], on="amfi_code")
    .merge(alpha_beta_df[["amfi_code", "alpha_annual_pct", "beta"]], on="amfi_code")
    .merge(dd_summary[["amfi_code", "max_drawdown_pct"]], on="amfi_code")
)
scorecard["fund_house"] = scorecard["amfi_code"].map(house_map)
scorecard["expense_ratio_pct"] = scorecard["amfi_code"].map(exp_map)

required_cols = ["cagr_3yr_pct", "sharpe", "alpha_annual_pct", "expense_ratio_pct", "max_drawdown_pct"]
assert not scorecard[required_cols].isna().any().any(), "Unexpected NaNs in scorecard inputs"

# Percentile ranks (0..100, higher = better)
scorecard["rank_3yr_return"] = scorecard["cagr_3yr_pct"].rank(pct=True, ascending=True) * 100
scorecard["rank_sharpe"] = scorecard["sharpe"].rank(pct=True, ascending=True) * 100
scorecard["rank_alpha"] = scorecard["alpha_annual_pct"].rank(pct=True, ascending=True) * 100
scorecard["rank_expense"] = scorecard["expense_ratio_pct"].rank(pct=True, ascending=False) * 100
# max_drawdown_pct is negative, so higher values are shallower/less negative drawdowns
scorecard["rank_drawdown"] = scorecard["max_drawdown_pct"].rank(pct=True, ascending=True) * 100

scorecard["score"] = (
    0.30 * scorecard["rank_3yr_return"]
    + 0.25 * scorecard["rank_sharpe"]
    + 0.20 * scorecard["rank_alpha"]
    + 0.15 * scorecard["rank_expense"]
    + 0.10 * scorecard["rank_drawdown"]
)

scorecard = scorecard.sort_values(["score", "amfi_code"], ascending=[False, True]).reset_index(drop=True)
scorecard.insert(0, "rank", np.arange(1, len(scorecard) + 1))

scorecard_cols = [
    "rank", "amfi_code", "scheme_name", "fund_house", "category",
    "cagr_3yr_pct", "sharpe", "sortino", "alpha_annual_pct", "beta",
    "expense_ratio_pct", "max_drawdown_pct",
    "rank_3yr_return", "rank_sharpe", "rank_alpha", "rank_expense", "rank_drawdown",
    "score",
]
scorecard = scorecard[scorecard_cols]
scorecard.to_csv(PROCESSED_DIR / "fund_scorecard.csv", index=False)

print("Top 10 Funds:")
print(scorecard.head(10).round(2).to_string(index=False))
print("\nBottom 5 Funds:")
print(scorecard.tail(5).round(2).to_string(index=False))

# %%
top15 = scorecard.head(15).iloc[::-1]
fig, ax = plt.subplots(figsize=(10, 6.5))
colors = [palette[c] for c in top15["category"]]
ax.barh(top15["scheme_name"], top15["score"], color=colors)
ax.set_title("Top 15 Funds by Composite Scorecard (0–100)")
ax.set_xlabel("Composite Score")
ax.set_xlim(0, 105)
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 9. Benchmark Comparison (Last 3 Years)

# %%
start_3yr = end_date - pd.DateOffset(years=3)
top5_codes = scorecard.head(5)["amfi_code"].tolist()

nav_3yr = nav.loc[nav.index >= start_3yr, top5_codes]
bench_3yr = benchmarks.loc[benchmarks.index >= start_3yr, ["NIFTY50", "NIFTY100"]]

rebased_funds = nav_3yr / nav_3yr.iloc[0] * 100.0
rebased_bench = bench_3yr / bench_3yr.iloc[0] * 100.0

fig, ax = plt.subplots(figsize=(12, 6.5), dpi=150)
fund_colors = sns.color_palette("tab10", n_colors=len(top5_codes))

for idx, code in enumerate(top5_codes):
    series = rebased_funds[code]
    ax.plot(series.index, series.values, color=fund_colors[idx], linewidth=1.8, label=label_map[code])
    ax.text(series.index[-1], series.values[-1], f"  {series.values[-1]:.1f}", color=fund_colors[idx], va="center", fontsize=8.5, fontweight="bold")

bench_styles = {
    "NIFTY50": {"color": "black", "linestyle": "--", "linewidth": 2.4},
    "NIFTY100": {"color": "dimgrey", "linestyle": "-.", "linewidth": 2.4},
}
for bname, style in bench_styles.items():
    series = rebased_bench[bname]
    ax.plot(series.index, series.values, label=bname, **style)
    ax.text(series.index[-1], series.values[-1], f"  {bname} ({series.values[-1]:.1f})", color=style["color"], va="center", fontsize=8.5, fontweight="bold")

ax.set_title("Top 5 funds vs Nifty 50 and Nifty 100 (last 3 years, rebased to 100)", fontsize=13)
ax.set_xlabel("Date", fontsize=11)
ax.set_ylabel("Value of 100 invested", fontsize=11)
ax.legend(loc="upper left", fontsize=8.5, frameon=True)
ax.margins(x=0.08)
plt.tight_layout()
plt.savefig(REPORTS_DIR / "benchmark_comparison.png", dpi=150)
plt.show()

# %%
fund_ret_3yr = nav_3yr.pct_change().dropna()
bench_ret_3yr = bench_3yr.pct_change().dropna()
aligned_3yr = fund_ret_3yr.index.intersection(bench_ret_3yr.index)

te_rows = []
for code in top5_codes:
    for bname in ["NIFTY50", "NIFTY100"]:
        diff = fund_ret_3yr.loc[aligned_3yr, code] - bench_ret_3yr.loc[aligned_3yr, bname]
        te_pct = diff.std(ddof=1) * np.sqrt(252) * 100
        te_rows.append({
            "fund": label_map[code],
            "benchmark": bname,
            "tracking_error_pct": te_pct,
        })

tracking_error_df = pd.DataFrame(te_rows)
tracking_error_df.to_csv(PROCESSED_DIR / "tracking_error.csv", index=False)
print("3-Year Annualized Tracking Error (%):")
print(tracking_error_df.round(3).to_string(index=False))

total_ret_rows = []
for code in top5_codes:
    tot_ret = (nav_3yr[code].iloc[-1] / nav_3yr[code].iloc[0] - 1.0) * 100
    total_ret_rows.append({"series": label_map[code], "total_return_3yr_pct": tot_ret})
for bname in ["NIFTY50", "NIFTY100"]:
    tot_ret = (bench_3yr[bname].iloc[-1] / bench_3yr[bname].iloc[0] - 1.0) * 100
    total_ret_rows.append({"series": bname, "total_return_3yr_pct": tot_ret})

total_ret_3yr_df = pd.DataFrame(total_ret_rows)
print("\n3-Year Total Return Comparison (%):")
print(total_ret_3yr_df.round(2).to_string(index=False))

# %% [markdown]
# ## 10. Key Findings & Caveats

# %%
top1 = scorecard.iloc[0]
top_cagr3 = cagr_table.iloc[0]
deepest = dd_summary.iloc[0]
equity_avg_r2 = alpha_beta_df[alpha_beta_df["category"] == "Equity"]["r_squared"].mean()
debt_avg_r2 = alpha_beta_df[alpha_beta_df["category"] == "Debt"]["r_squared"].mean()
nifty50_tot = total_ret_3yr_df.loc[total_ret_3yr_df["series"] == "NIFTY50", "total_return_3yr_pct"].values[0]
nifty100_tot = total_ret_3yr_df.loc[total_ret_3yr_df["series"] == "NIFTY100", "total_return_3yr_pct"].values[0]

summary_md = f"""
### Summary of Computed Results
- **Universe & Window:** {nav.shape[1]} mutual funds ({(fund_master['category'] == 'Equity').sum()} Equity, {(fund_master['category'] == 'Debt').sum()} Debt) over {nav.shape[0]} trading days ({start_date.date()} to {end_date.date()}, {full_years:.2f} years).
- **Daily Return Sanity:** Pooled daily returns ranged from {pooled_returns.min()*100:.2f}% to +{pooled_returns.max()*100:.2f}%, with {extreme_days} fund-days exceeding +/-10%.
- **Top 3-Year CAGR:** {top_cagr3['scheme_name']} at {top_cagr3['cagr_3yr_pct']:.2f}%.
- **Top Scorecard Fund:** #{int(top1['rank'])} {top1['scheme_name']} (Score: {top1['score']:.2f}/100, 3yr CAGR: {top1['cagr_3yr_pct']:.2f}%, Sharpe: {top1['sharpe']:.2f}, Annual Alpha: {top1['alpha_annual_pct']:.2f}%).
- **Deepest Drawdown:** {deepest['scheme_name']} at {deepest['max_drawdown_pct']:.2f}% (peak {deepest['peak_date']} to trough {deepest['trough_date']}).
- **Regression Fit vs NIFTY100:** Average $R^2$ is {equity_avg_r2:.3f} for Equity funds vs {debt_avg_r2:.3f} for Debt funds.
- **3-Year Benchmark Total Returns (in the supplied dataset):** NIFTY50 returned {nifty50_tot:.2f}% and NIFTY100 returned {nifty100_tot:.2f}%.
- **Computed vs Reported 3yr Return Agreement:** Spearman $\\rho$ = {spearman_3yr_corr:.3f}, mean absolute difference = {mad_3yr:.2f}%.

### Methodological Caveats
1. **5-Year CAGR Not Computable:** The NAV series covers ~{full_years:.2f} years, so 5-year CAGR is `NaN`; `cagr_since_start_pct` reflects the full available period and is not a 5-year figure.
2. **Computed vs Reported Return Mismatch:** Computed CAGRs from `02_nav_history.csv` differ from reported returns in `07_scheme_performance.csv` (MAD of {mad_1yr:.2f}% for 1yr and {mad_3yr:.2f}% for 3yr).
3. **Constant Risk-Free Rate:** Sharpe and Sortino ratios assume a constant 6.5% annual risk-free rate (RBI repo rate proxy) across the entire period.
4. **Debt Funds vs Equity Index:** Regressing Debt funds against `NIFTY100` yields near-zero $R^2$ and uninformative beta/alpha estimates; the scorecard also evaluates Equity and Debt funds on the same scale.
5. **Forward-Filled Days Excluded:** Calendar-day forward-filled rows (`is_filled == 1`) were excluded from all return, volatility, and regression calculations to avoid artificial zero-return days.
"""

display(Markdown(summary_md))
