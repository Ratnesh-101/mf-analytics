# %% [markdown]
# # Indian Mutual Fund Industry — Exploratory Data Analysis
#
# Comprehensive exploratory analysis of 40 mutual fund schemes, daily NAVs, AUM snapshots of 10 fund houses, monthly SIP inflows, category flows, industry folios, investor transactions, equity portfolio holdings, and benchmark indices.

# %%
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from IPython.display import Markdown, display

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
DATA = ROOT / "data" / "processed"
CHARTS = ROOT / "reports" / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)

pio.renderers.default = "png"
pio.templates.default = "plotly_white"
sns.set_theme(style="whitegrid", palette="tab10")
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "font.size": 10,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
})

PALETTE = sns.color_palette("tab10").as_hex()


def save_mpl(fig, filename: str) -> None:
    fig.savefig(CHARTS / filename, dpi=150, bbox_inches="tight")


def save_plotly(fig, filename: str) -> None:
    fig.write_image(CHARTS / filename, width=1200, height=650, scale=2)
    fig.show()


# %%
fund_master = pd.read_csv(DATA / "01_fund_master.csv")
nav_raw = pd.read_csv(DATA / "02_nav_history.csv")
aum_df = pd.read_csv(DATA / "03_aum_by_fund_house.csv")
sip_df = pd.read_csv(DATA / "04_monthly_sip_inflows.csv")
cat_inflows = pd.read_csv(DATA / "05_category_inflows.csv")
folio_df = pd.read_csv(DATA / "06_industry_folio_count.csv")
perf_df = pd.read_csv(DATA / "07_scheme_performance.csv")
tx_df = pd.read_csv(DATA / "08_investor_transactions.csv")
holdings_df = pd.read_csv(DATA / "09_portfolio_holdings.csv")
bench_df = pd.read_csv(DATA / "10_benchmark_indices.csv")
scorecard_df = pd.read_csv(DATA / "fund_scorecard.csv")

nav_df = nav_raw[nav_raw["is_filled"] == 0].copy()
nav_df["date"] = pd.to_datetime(nav_df["date"])
aum_df["date"] = pd.to_datetime(aum_df["date"])
sip_df["month"] = pd.to_datetime(sip_df["month"])
cat_inflows["month"] = pd.to_datetime(cat_inflows["month"])
folio_df["month"] = pd.to_datetime(folio_df["month"])
tx_df["transaction_date"] = pd.to_datetime(tx_df["transaction_date"])
bench_df["date"] = pd.to_datetime(bench_df["date"])

# %% [markdown]
# ## 1. Rebased NAV Trend vs NIFTY50 Benchmark
#
# All 40 schemes are rebased to 100 at their first trading day (`is_filled == 0`) because raw NAV levels vary widely across schemes. The 2023 bull run and the 2024 peak-to-trough correction on NIFTY50 are shaded for regime context.

# %%
nav_merged = nav_df.sort_values(["amfi_code", "date"]).merge(
    fund_master[["amfi_code", "scheme_name", "category"]], on="amfi_code", how="left"
)
nav_merged["rebased_nav"] = nav_merged.groupby("amfi_code")["nav"].transform(
    lambda s: s / s.iloc[0] * 100.0
)

nifty = bench_df[bench_df["index_name"] == "NIFTY50"].sort_values("date").copy()
nifty["rebased"] = nifty["close_value"] / nifty["close_value"].iloc[0] * 100.0

nifty_2024 = nifty[nifty["date"].dt.year == 2024]
peak_2024 = nifty_2024.loc[nifty_2024["close_value"].idxmax()]
post_peak_2024 = nifty_2024[nifty_2024["date"] >= peak_2024["date"]]
trough_2024 = post_peak_2024.loc[post_peak_2024["close_value"].idxmin()]
nifty_2024_fall_pct = (trough_2024["close_value"] / peak_2024["close_value"] - 1.0) * 100.0

nifty_yearly_ret = {}
for yr in [2023, 2024, 2025]:
    sub = nifty[nifty["date"].dt.year == yr]["close_value"]
    nifty_yearly_ret[yr] = (sub.iloc[-1] / sub.iloc[0] - 1.0) * 100.0

cat_colors = {"Equity": PALETTE[0], "Debt": PALETTE[1]}
fig = go.Figure()
seen_cats = set()
for code, grp in nav_merged.groupby("amfi_code"):
    cat = grp["category"].iloc[0]
    show_leg = cat not in seen_cats
    seen_cats.add(cat)
    fig.add_trace(
        go.Scatter(
            x=grp["date"],
            y=grp["rebased_nav"],
            mode="lines",
            name=f"{cat} Funds",
            legendgroup=cat,
            showlegend=show_leg,
            line=dict(color=cat_colors.get(cat, PALETTE[2]), width=1),
            opacity=0.45,
            hovertemplate=f"{grp['scheme_name'].iloc[0]}<br>%{{x|%Y-%m-%d}}: %{{y:.1f}}<extra></extra>",
        )
    )

fig.add_trace(
    go.Scatter(
        x=nifty["date"],
        y=nifty["rebased"],
        mode="lines",
        name="NIFTY50",
        line=dict(color="black", width=3),
    )
)

fig.add_vrect(
    x0="2023-01-01", x1="2023-12-31",
    fillcolor="green", opacity=0.10, line_width=0,
    annotation_text="2023 Bull Run", annotation_position="top left",
)
fig.add_vrect(
    x0=peak_2024["date"], x1=trough_2024["date"],
    fillcolor="red", opacity=0.12, line_width=0,
    annotation_text=f"2024 Correction ({nifty_2024_fall_pct:.1f}%)",
    annotation_position="top left",
)

fig.add_annotation(
    x=peak_2024["date"], y=peak_2024["rebased"],
    text=f"Peak {peak_2024['date'].strftime('%b %d')} ({nifty_2024_fall_pct:.1f}% fall)",
    showarrow=True, arrowhead=2, ay=-60, bgcolor="rgba(255,255,255,0.9)", bordercolor="#444",
)
fig.add_annotation(
    x=trough_2024["date"], y=trough_2024["rebased"],
    text=f"Trough {trough_2024['date'].strftime('%b %d')}",
    showarrow=True, arrowhead=2, ay=45, bgcolor="rgba(255,255,255,0.9)", bordercolor="#444",
)

fig.update_layout(
    title="Rebased NAV Growth (40 Schemes) vs NIFTY50 (Base = 100)",
    xaxis_title="Trading Date",
    yaxis_title="Rebased Value (Base = 100, Index Points)",
    legend_title="Series",
)
save_plotly(fig, "01_nav_trend.png")

display(Markdown(
    f"**NIFTY50 calendar-year returns in the supplied dataset:** 2023: **{nifty_yearly_ret[2023]:+.2f}%**, "
    f"2024: **{nifty_yearly_ret[2024]:+.2f}%**, 2025: **{nifty_yearly_ret[2025]:+.2f}%** "
    f"(showing weakness continuing into 2025). The 2024 peak-to-trough decline ran from "
    f"{peak_2024['date'].strftime('%Y-%m-%d')} to {trough_2024['date'].strftime('%Y-%m-%d')} "
    f"({nifty_2024_fall_pct:.2f}%)."
))

# %% [markdown]
# ## 2. Fund House AUM Growth (2022–2025)
#
# Grouped bar chart of AUM (`aum_lakh_crore`) across the 10 fund houses, sorted by 2025 AUM.
# *Data limit:* `03_aum_by_fund_house.csv` contains only 9 snapshot dates; each year uses the latest snapshot available (`2022-09-30`, `2023-09-30`, `2024-12-31`, `2025-12-31`).

# %%
aum_df["year"] = aum_df["date"].dt.year
latest_snap_by_year = aum_df.groupby("year")["date"].max()
aum_yearly = aum_df[aum_df["date"] == aum_df["year"].map(latest_snap_by_year)].copy()
fh_order = (
    aum_yearly[aum_yearly["year"] == 2025]
    .sort_values("aum_lakh_crore", ascending=False)["fund_house"]
    .tolist()
)

fig, ax = plt.subplots(figsize=(13, 6))
sns.barplot(
    data=aum_yearly,
    x="fund_house",
    y="aum_lakh_crore",
    hue="year",
    order=fh_order,
    palette="tab10",
    ax=ax,
)

sbi_idx = fh_order.index("SBI Mutual Fund")
sbi_2025_val = aum_yearly.loc[
    (aum_yearly["fund_house"] == "SBI Mutual Fund") & (aum_yearly["year"] == 2025),
    "aum_lakh_crore",
].iloc[0]
sbi_bar = ax.containers[-1][sbi_idx]
ax.annotate(
    f"Rank 1: {sbi_2025_val:.1f} L Cr",
    xy=(sbi_bar.get_x() + sbi_bar.get_width() / 2, sbi_bar.get_height()),
    xytext=(sbi_bar.get_x() + sbi_bar.get_width() / 2 + 0.9, sbi_bar.get_height() - 0.2),
    arrowprops=dict(arrowstyle="->", color="black"),
    fontweight="bold",
    fontsize=10,
)

ax.set_ylim(0, sbi_2025_val * 1.12)
ax.set_title("Fund House AUM by Year (Latest Snapshot per Year)", pad=12)
ax.set_xlabel("Fund House")
ax.set_ylabel("AUM (Lakh Crore INR)")
ax.tick_params(axis="x", rotation=30)
for label in ax.get_xticklabels():
    label.set_ha("right")
ax.legend(title="Year")
save_mpl(fig, "02_aum_grouped_bar.png")
plt.show()

# %% [markdown]
# ## 3. Monthly SIP Inflow Trend (Jan 2022 – Dec 2025)
#
# Monthly industry SIP inflows in crore INR alongside the 12-month rolling average, highlighting the all-time high.

# %%
sip_sorted = sip_df.sort_values("month").copy()
sip_sorted["rolling_12m"] = sip_sorted["sip_inflow_crore"].rolling(12).mean()
sip_max = sip_sorted.loc[sip_sorted["sip_inflow_crore"].idxmax()]
sip_min = sip_sorted.iloc[0]

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=sip_sorted["month"],
        y=sip_sorted["sip_inflow_crore"],
        mode="lines+markers",
        name="Monthly SIP Inflow",
        line=dict(color=PALETTE[0], width=2),
    )
)
fig.add_trace(
    go.Scatter(
        x=sip_sorted["month"],
        y=sip_sorted["rolling_12m"],
        mode="lines",
        name="12-Month Rolling Mean",
        line=dict(color=PALETTE[1], width=2.5, dash="dash"),
    )
)
fig.add_annotation(
    x=sip_max["month"],
    y=sip_max["sip_inflow_crore"],
    text=f"ATH: {sip_max['month'].strftime('%b %Y')} ({sip_max['sip_inflow_crore']:,.0f} Cr)",
    showarrow=True,
    arrowhead=2,
    ax=-80,
    ay=-35,
)
fig.update_layout(
    title="Monthly Mutual Fund SIP Inflows (Jan 2022 – Dec 2025)",
    xaxis_title="Month",
    yaxis_title="SIP Inflow (Crore INR)",
    legend_title="Series",
)
save_plotly(fig, "03_sip_inflow_trend.png")

# %% [markdown]
# ## 4. Category Net Inflow Heatmap (Apr 2024 – Mar 2025)
#
# Monthly net inflows (`net_inflow_crore`) across 12 fund categories using a diverging scale centred at zero.
# *Data limit:* `05_category_inflows.csv` covers only the 12-month window from April 2024 to March 2025.

# %%
cat_piv = cat_inflows.pivot(index="category", columns="month", values="net_inflow_crore")
cat_piv = cat_piv.reindex(sorted(cat_piv.columns), axis=1)
cat_piv.columns = [c.strftime("%b-%y") for c in cat_piv.columns]

fig, ax = plt.subplots(figsize=(14, 7))
sns.heatmap(
    cat_piv,
    cmap="RdBu",
    center=0,
    annot=True,
    fmt=".0f",
    linewidths=0.5,
    cbar_kws={"label": "Net Inflow (Crore INR)"},
    ax=ax,
)
ax.set_title("Monthly Net Inflows by Category (Crore INR, Apr 2024 – Mar 2025)")
ax.set_xlabel("Month")
ax.set_ylabel("Fund Category")
ax.tick_params(axis="x", rotation=30)
save_mpl(fig, "04_category_inflow_heatmap.png")
plt.show()

# %% [markdown]
# ## 5. Investor Age Group Distribution
#
# Unique investors counted once by `investor_id` (first transaction record per investor).
# *Data limit:* `08_investor_transactions.csv` spans only `2024-01-01` to `2025-05-30`.

# %%
unique_inv = tx_df.drop_duplicates(subset="investor_id", keep="first").copy()
n_unique_investors = len(unique_inv)
age_counts = unique_inv["age_group"].value_counts().sort_index()

fig, ax = plt.subplots(figsize=(8, 6))
ax.pie(
    age_counts.values,
    labels=age_counts.index,
    autopct="%1.1f%%",
    startangle=90,
    colors=PALETTE[: len(age_counts)],
    pctdistance=0.78,
)
ax.set_title(f"Unique Investor Distribution by Age Group (n = {n_unique_investors:,} Investors)")
save_mpl(fig, "05_age_group_pie.png")
plt.show()

# %% [markdown]
# ## 6. SIP Transaction Amount by Age Group
#
# Distribution of individual SIP transaction amounts (`amount_inr`) across age groups on a logarithmic y-axis due to strong right-skew.

# %%
sip_tx = tx_df[tx_df["transaction_type"] == "SIP"].copy()
age_order = sorted(sip_tx["age_group"].dropna().unique())

fig, ax = plt.subplots(figsize=(10, 6))
sns.boxplot(
    data=sip_tx,
    x="age_group",
    y="amount_inr",
    order=age_order,
    hue="age_group",
    hue_order=age_order,
    palette="tab10",
    legend=False,
    ax=ax,
)
ax.set_yscale("log")
ax.set_title("SIP Transaction Amount Distribution by Age Group (Log Scale)")
ax.set_xlabel("Age Group (Years)")
ax.set_ylabel("SIP Amount (INR, Log Scale)")
save_mpl(fig, "06_sip_amount_by_age_box.png")
plt.show()

# %% [markdown]
# ## 7. Gender Split & Average SIP Amount
#
# Unique investor share by gender (left) alongside mean SIP ticket size per transaction by gender (right).

# %%
gender_counts = unique_inv["gender"].value_counts()
gender_sip_mean = sip_tx.groupby("gender")["amount_inr"].mean().reindex(gender_counts.index)

fig, axes = plt.subplots(1, 2, figsize=(12, 5))
axes[0].pie(
    gender_counts.values,
    labels=gender_counts.index,
    autopct="%1.1f%%",
    startangle=90,
    colors=PALETTE[: len(gender_counts)],
    wedgeprops=dict(width=0.45),
    pctdistance=0.78,
)
axes[0].set_title(f"Unique Investors by Gender (n = {n_unique_investors:,})")

bars = axes[1].bar(
    gender_sip_mean.index,
    gender_sip_mean.values,
    color=PALETTE[: len(gender_sip_mean)],
)
for bar in bars:
    h = bar.get_height()
    axes[1].text(
        bar.get_x() + bar.get_width() / 2,
        h,
        f"INR {h:,.0f}",
        ha="center",
        va="bottom",
        fontsize=9,
    )
axes[1].set_title("Mean SIP Amount by Gender")
axes[1].set_xlabel("Gender")
axes[1].set_ylabel("Mean SIP Amount (INR)")
axes[1].set_ylim(0, gender_sip_mean.max() * 1.15)
save_mpl(fig, "07_gender_split_and_sip.png")
plt.show()

# %% [markdown]
# ## 8. SIP Amount by State
#
# Total SIP volume (`amount_inr` converted to crore INR) across states, sorted from highest to lowest.

# %%
state_sip_cr = (
    sip_tx.groupby("state")["amount_inr"].sum().div(1e7).sort_values(ascending=True)
)

fig, ax = plt.subplots(figsize=(11, 7))
bars = ax.barh(state_sip_cr.index, state_sip_cr.values, color=PALETTE[0])
for bar in bars:
    w = bar.get_width()
    ax.text(w + state_sip_cr.max() * 0.01, bar.get_y() + bar.get_height() / 2, f"{w:.2f} Cr", va="center", fontsize=9)
ax.set_title("Total SIP Amount by State (Crore INR)")
ax.set_xlabel("Total SIP Amount (Crore INR)")
ax.set_ylabel("State")
ax.set_xlim(0, state_sip_cr.max() * 1.15)
save_mpl(fig, "08_sip_by_state.png")
plt.show()

# %% [markdown]
# ## 9. T30 vs B30 Cities — SIP Amount Share
#
# Share of total SIP transaction value originating from Top-30 (T30) vs Beyond-30 (B30) cities.

# %%
tier_sip_cr = sip_tx.groupby("city_tier")["amount_inr"].sum().div(1e7)

fig, ax = plt.subplots(figsize=(7, 6))
ax.pie(
    tier_sip_cr.values,
    labels=[f"{k} ({v:.2f} Cr)" for k, v in tier_sip_cr.items()],
    autopct="%1.1f%%",
    startangle=90,
    colors=PALETTE[: len(tier_sip_cr)],
)
ax.set_title("SIP Amount Share: T30 vs B30 Cities")
save_mpl(fig, "09_t30_vs_b30_pie.png")
plt.show()

# %% [markdown]
# ## 10. Industry Folio Count Growth (2022–2025)
#
# Growth in total mutual fund folios (`total_folios_crore`), highlighting the 15, 20, and 25 crore milestones.
# *Data limit:* `06_industry_folio_count.csv` has 21 irregular observation dates rather than a continuous monthly series.

# %%
folio_sorted = folio_df.sort_values("month").copy()
folio_start = folio_sorted.iloc[0]
folio_end = folio_sorted.iloc[-1]

fig = go.Figure()
fig.add_trace(
    go.Scatter(
        x=folio_sorted["month"],
        y=folio_sorted["total_folios_crore"],
        mode="lines+markers",
        name="Total Folios",
        line=dict(color=PALETTE[0], width=2.5),
    )
)

milestones = [15, 20, 25]
for m in milestones:
    hit = folio_sorted[folio_sorted["total_folios_crore"] >= m]
    if not hit.empty:
        row = hit.iloc[0]
        fig.add_trace(
            go.Scatter(
                x=[row["month"]],
                y=[row["total_folios_crore"]],
                mode="markers",
                marker=dict(size=10, color=PALETTE[3], symbol="diamond"),
                name=f"Crossed {m} Cr",
                showlegend=False,
            )
        )
        fig.add_annotation(
            x=row["month"],
            y=row["total_folios_crore"],
            text=f">{m} Cr: {row['month'].strftime('%b %Y')} ({row['total_folios_crore']:.2f} Cr)",
            showarrow=True,
            arrowhead=2,
            ax=-45,
            ay=-35,
        )

fig.add_annotation(
    x=folio_start["month"],
    y=folio_start["total_folios_crore"],
    text=f"Start: {folio_start['month'].strftime('%b %Y')} ({folio_start['total_folios_crore']:.2f} Cr)",
    showarrow=True,
    arrowhead=2,
    ax=50,
    ay=-30,
)
fig.add_annotation(
    x=folio_end["month"],
    y=folio_end["total_folios_crore"],
    text=f"End: {folio_end['month'].strftime('%b %Y')} ({folio_end['total_folios_crore']:.2f} Cr)",
    showarrow=True,
    arrowhead=2,
    ax=-55,
    ay=30,
)

fig.update_layout(
    title="Industry Mutual Fund Folio Count Growth (Crore Folios)",
    xaxis_title="Observation Date (Irregular Intervals)",
    yaxis_title="Total Folios (Crore)",
    legend_title="Series",
)
save_plotly(fig, "10_folio_growth.png")

# %% [markdown]
# ## 11. Daily Return Correlation Matrix — Top 10 Equity Funds by AUM
#
# Pairwise Pearson correlation of daily trading-day returns (`is_filled == 0`) for the 10 Equity funds (`01_fund_master` category == "Equity") with the largest `aum_crore` in `07_scheme_performance.csv`.

# %%
eq_codes = fund_master.loc[fund_master["category"] == "Equity", "amfi_code"]
top10_eq = perf_df[perf_df["amfi_code"].isin(eq_codes)].nlargest(10, "aum_crore").copy()

short_names = {}
for _, r in top10_eq.iterrows():
    lbl = (
        r["scheme_name"]
        .replace(" - Regular Plan - Growth", " (Reg)")
        .replace(" - Direct Plan - Growth", " (Dir)")
        .replace(" - Regular - Growth", " (Reg)")
        .replace(" - Direct - Growth", " (Dir)")
    )
    short_names[r["amfi_code"]] = lbl

nav_top10 = nav_df[nav_df["amfi_code"].isin(top10_eq["amfi_code"])].pivot(
    index="date", columns="amfi_code", values="nav"
)
ret_top10 = nav_top10.sort_index().pct_change().dropna(how="all")
corr_mat = ret_top10.corr()
corr_mat.index = [short_names[c] for c in corr_mat.index]
corr_mat.columns = [short_names[c] for c in corr_mat.columns]

off_diag_mask = ~np.eye(len(corr_mat), dtype=bool)
off_diag_vals = corr_mat.values[off_diag_mask]
min_off_corr = float(off_diag_vals.min())
max_off_corr = float(off_diag_vals.max())

fig, ax = plt.subplots(figsize=(11, 9))
sns.heatmap(
    corr_mat,
    annot=True,
    fmt=".2f",
    vmin=-1,
    vmax=1,
    cmap="coolwarm",
    linewidths=0.5,
    cbar_kws={"label": "Daily Return Correlation"},
    ax=ax,
)
ax.set_title("Daily Return Correlation Matrix: Top 10 Equity Funds by AUM")
ax.tick_params(axis="x", rotation=35)
for label in ax.get_xticklabels():
    label.set_ha("right")
save_mpl(fig, "11_equity_return_corr.png")
plt.show()

display(Markdown(
    f"Computed off-diagonal daily return correlations range from a minimum of **{min_off_corr:.2f}** "
    f"to a maximum of **{max_off_corr:.2f}**."
))

# %% [markdown]
# ## 12. Equity Portfolio Sector Allocation
#
# Aggregate sector weights by `market_value_cr` across all 34 equity funds in `09_portfolio_holdings.csv` (sectors under 3% are grouped into "Other").

# %%
sector_mv = holdings_df.groupby("sector")["market_value_cr"].sum()
sector_pct = sector_mv / sector_mv.sum() * 100.0
major_sectors = sector_mv[sector_pct >= 3.0].sort_values(ascending=False)
other_mv = sector_mv[sector_pct < 3.0].sum()
if other_mv > 0:
    sector_plot = pd.concat([major_sectors, pd.Series({"Other (<3%)": other_mv})])
else:
    sector_plot = major_sectors

fig, ax = plt.subplots(figsize=(9, 7))
ax.pie(
    sector_plot.values,
    labels=sector_plot.index,
    autopct="%1.1f%%",
    startangle=90,
    colors=PALETTE[: len(sector_plot)],
    wedgeprops=dict(width=0.45),
    pctdistance=0.78,
)
ax.set_title("Aggregate Equity Holdings by Sector (% of Market Value)")
save_mpl(fig, "12_sector_allocation_donut.png")
plt.show()

# %% [markdown]
# ## 13. SBI Mutual Fund Share of AUM (10 Tracked Fund Houses)
#
# SBI Mutual Fund's percentage share of AUM of the 10 tracked fund houses across each of the 9 snapshot dates.

# %%
total_by_date = aum_df.groupby("date")["aum_lakh_crore"].sum()
sbi_by_date = (
    aum_df[aum_df["fund_house"] == "SBI Mutual Fund"]
    .set_index("date")["aum_lakh_crore"]
    .sort_index()
)
sbi_share_pct = (sbi_by_date / total_by_date.loc[sbi_by_date.index] * 100.0)

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(sbi_share_pct.index, sbi_share_pct.values, marker="o", linewidth=2, color=PALETTE[0])
for dt, val in sbi_share_pct.items():
    ax.text(dt, val + 0.25, f"{val:.1f}%", ha="center", va="bottom", fontsize=9)
ax.set_title("SBI Share of AUM, 10 Tracked Fund Houses (9 Snapshot Dates)")
ax.set_xlabel("Snapshot Date")
ax.set_ylabel("AUM Share (%)")
ax.set_ylim(sbi_share_pct.min() - 1.5, sbi_share_pct.max() + 1.5)
save_mpl(fig, "13_sbi_aum_share.png")
plt.show()

# %% [markdown]
# ## 14. Transaction Type Mix (Count & Amount)
#
# Comparison of transaction count (left) and total transaction value in crore INR (right) across transaction types (`2024-01-01` to `2025-05-30`).

# %%
tx_summary = tx_df.groupby("transaction_type").agg(
    tx_count=("amount_inr", "count"),
    amount_cr=("amount_inr", lambda s: s.sum() / 1e7),
).sort_values("tx_count", ascending=False)

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
b1 = axes[0].bar(tx_summary.index, tx_summary["tx_count"], color=PALETTE[: len(tx_summary)])
for bar in b1:
    h = bar.get_height()
    axes[0].text(bar.get_x() + bar.get_width() / 2, h, f"{h:,.0f}", ha="center", va="bottom", fontsize=9)
axes[0].set_title("Transaction Count by Type")
axes[0].set_xlabel("Transaction Type")
axes[0].set_ylabel("Number of Transactions")
axes[0].set_ylim(0, tx_summary["tx_count"].max() * 1.15)
axes[0].tick_params(axis="x", rotation=20)

b2 = axes[1].bar(tx_summary.index, tx_summary["amount_cr"], color=PALETTE[: len(tx_summary)])
for bar in b2:
    h = bar.get_height()
    axes[1].text(bar.get_x() + bar.get_width() / 2, h, f"{h:,.1f} Cr", ha="center", va="bottom", fontsize=9)
axes[1].set_title("Transaction Value by Type (Crore INR)")
axes[1].set_xlabel("Transaction Type")
axes[1].set_ylabel("Total Amount (Crore INR)")
axes[1].set_ylim(0, tx_summary["amount_cr"].max() * 1.15)
axes[1].tick_params(axis="x", rotation=20)
save_mpl(fig, "14_tx_type_mix.png")
plt.show()

# %% [markdown]
# ## 15. Monthly Transaction Amount Trend by Type
#
# Monthly transaction volume (crore INR) broken down by `transaction_type` over `2024-01` to `2025-05`.

# %%
tx_df["tx_month"] = tx_df["transaction_date"].dt.to_period("M").dt.to_timestamp()
monthly_tx = (
    tx_df.groupby(["tx_month", "transaction_type"])["amount_inr"]
    .sum()
    .div(1e7)
    .reset_index(name="amount_cr")
)

fig = px.line(
    monthly_tx,
    x="tx_month",
    y="amount_cr",
    color="transaction_type",
    markers=True,
    color_discrete_sequence=PALETTE,
    title="Monthly Transaction Amount by Type (Jan 2024 – May 2025)",
    labels={
        "tx_month": "Month",
        "amount_cr": "Transaction Amount (Crore INR)",
        "transaction_type": "Transaction Type",
    },
)
save_plotly(fig, "15_monthly_tx_trend.png")

# %% [markdown]
# ## 16. SIP Payment Mode Split
#
# Breakdown of SIP transaction counts across payment modes (`payment_mode`).

# %%
pm_counts = sip_tx["payment_mode"].value_counts()
pm_pct = pm_counts / pm_counts.sum() * 100.0

fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.bar(pm_counts.index, pm_counts.values, color=PALETTE[: len(pm_counts)])
for bar, pct in zip(bars, pm_pct.values):
    h = bar.get_height()
    ax.text(
        bar.get_x() + bar.get_width() / 2,
        h,
        f"{h:,.0f}\n({pct:.1f}%)",
        ha="center",
        va="bottom",
        fontsize=9,
    )
ax.set_title("SIP Transactions by Payment Mode")
ax.set_xlabel("Payment Mode")
ax.set_ylabel("SIP Transaction Count")
ax.set_ylim(0, pm_counts.max() * 1.18)
save_mpl(fig, "16_sip_payment_mode.png")
plt.show()

# %% [markdown]
# ## 17. KYC Status by City Tier
#
# Percentage breakdown of `kyc_status` across T30 and B30 city tiers, highlighting the share of pending KYC records.

# %%
kyc_pct = pd.crosstab(tx_df["city_tier"], tx_df["kyc_status"], normalize="index") * 100.0

fig, ax = plt.subplots(figsize=(8, 5))
kyc_pct.plot(kind="bar", stacked=True, color=PALETTE[: kyc_pct.shape[1]], ax=ax)
if "Pending" in kyc_pct.columns:
    pending_idx = list(kyc_pct.columns).index("Pending")
    for i, tier in enumerate(kyc_pct.index):
        bottom = kyc_pct.iloc[i, :pending_idx].sum()
        val = kyc_pct.loc[tier, "Pending"]
        ax.text(i, bottom + val / 2, f"{val:.1f}% Pending", ha="center", va="center", color="white", fontweight="bold", fontsize=9)
ax.set_title("KYC Status Share by City Tier (%)")
ax.set_xlabel("City Tier")
ax.set_ylabel("Share of Transactions (%)")
ax.tick_params(axis="x", rotation=0)
ax.legend(title="KYC Status", bbox_to_anchor=(1.02, 1), loc="upper left")
save_mpl(fig, "17_kyc_by_city_tier.png")
plt.show()

# %% [markdown]
# ## 18. Expense Ratio vs 3-Year CAGR
#
# Scatter plot of `expense_ratio_pct` vs `cagr_3yr_pct` from `fund_scorecard.csv`, coloured by broad category with an OLS trendline.

# %%
exp_cagr_corr = scorecard_df["expense_ratio_pct"].corr(scorecard_df["cagr_3yr_pct"])
slope, intercept = np.polyfit(scorecard_df["expense_ratio_pct"], scorecard_df["cagr_3yr_pct"], 1)
x_line = np.linspace(scorecard_df["expense_ratio_pct"].min(), scorecard_df["expense_ratio_pct"].max(), 100)

fig, ax = plt.subplots(figsize=(10, 6))
sns.scatterplot(
    data=scorecard_df,
    x="expense_ratio_pct",
    y="cagr_3yr_pct",
    hue="category",
    palette="tab10",
    s=70,
    ax=ax,
)
ax.plot(x_line, slope * x_line + intercept, color="black", linestyle="--", linewidth=1.8, label=f"OLS Trendline (r = {exp_cagr_corr:.2f})")
ax.set_title("Expense Ratio vs 3-Year CAGR (Fund Scorecard)")
ax.set_xlabel("Expense Ratio (%)")
ax.set_ylabel("3-Year CAGR (%)")
ax.legend(title="Category / Fit")
save_mpl(fig, "18_expense_vs_cagr.png")
plt.show()
print(f"Pearson correlation between expense_ratio_pct and cagr_3yr_pct: {exp_cagr_corr:.4f}")

# %% [markdown]
# ## 19. Cumulative Net Inflow by Category (Apr 2024 – Mar 2025)
#
# Sum of `net_inflow_crore` over the 12 available months per category, coloured green for net inflows and red for net outflows.

# %%
cat_totals = cat_inflows.groupby("category")["net_inflow_crore"].sum().sort_values(ascending=True)
bar_colors = ["#2ca02c" if v >= 0 else "#d62728" for v in cat_totals.values]

fig, ax = plt.subplots(figsize=(11, 7))
bars = ax.barh(cat_totals.index, cat_totals.values, color=bar_colors)
pad = (cat_totals.max() - cat_totals.min()) * 0.015
for bar in bars:
    w = bar.get_width()
    ha = "left" if w >= 0 else "right"
    offset = pad if w >= 0 else -pad
    ax.text(w + offset, bar.get_y() + bar.get_height() / 2, f"{w:,.0f} Cr", va="center", ha=ha, fontsize=9)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_title("12-Month Cumulative Net Inflow by Category (Apr 2024 – Mar 2025)")
ax.set_xlabel("Cumulative Net Inflow (Crore INR)")
ax.set_ylabel("Fund Category")
ax.set_xlim(cat_totals.min() - pad * 8, cat_totals.max() + pad * 8)
save_mpl(fig, "19_net_category_inflow_total.png")
plt.show()

# %% [markdown]
# ## Key Findings

# %%
top_age_grp = age_counts.idxmax()
top_age_pct = age_counts.max() / n_unique_investors * 100.0
top_state = state_sip_cr.idxmax()
top_state_val = state_sip_cr.max()
t30_share_pct = tier_sip_cr.get("T30", 0.0) / tier_sip_cr.sum() * 100.0
folio_multiple = folio_end["total_folios_crore"] / folio_start["total_folios_crore"]
top_sector = sector_pct.idxmax()
top_sector_pct = sector_pct.max()
sip_growth_pct = (sip_max["sip_inflow_crore"] / sip_min["sip_inflow_crore"] - 1.0) * 100.0
strongest_cat = cat_totals.idxmax()
strongest_cat_val = cat_totals.max()
weakest_cat = cat_totals.idxmin()
weakest_cat_val = cat_totals.min()
sbi_latest_share = sbi_share_pct.iloc[-1]
top_tx_type = tx_summary["tx_count"].idxmax()
top_tx_pct = tx_summary.loc[top_tx_type, "tx_count"] / tx_summary["tx_count"].sum() * 100.0

findings = [
    f"1. **Benchmark regimes:** In the supplied dataset, NIFTY50 returned **{nifty_yearly_ret[2023]:+.1f}%** in 2023 before falling **{nifty_2024_fall_pct:.1f}%** peak-to-trough in 2024 (calendar-year **{nifty_yearly_ret[2024]:+.1f}%**) with weakness continuing in 2025 (**{nifty_yearly_ret[2025]:+.1f}%**) (see chart 01: 01_nav_trend.png).",
    f"2. **SBI AUM dominance:** SBI Mutual Fund ranked #1 in 2025 at **{sbi_2025_val:.2f} lakh crore INR**, representing **{sbi_latest_share:.1f}%** of AUM across 10 tracked fund houses (see chart 02: 02_aum_grouped_bar.png; chart 13: 13_sbi_aum_share.png).",
    f"3. **SIP expansion & ATH:** Monthly SIP inflows grew **{sip_growth_pct:.1f}%** from {sip_min['month'].strftime('%b %Y')} to an all-time high of **{sip_max['sip_inflow_crore']:,.0f} crore INR** in {sip_max['month'].strftime('%b %Y')} (see chart 03: 03_sip_inflow_trend.png).",
    f"4. **Category flow leaders & laggards:** Over Apr 2024–Mar 2025, **{strongest_cat}** led cumulative net inflows at **{strongest_cat_val:,.0f} crore INR**, while **{weakest_cat}** recorded the weakest net flow at **{weakest_cat_val:,.0f} crore INR** (see chart 04: 04_category_inflow_heatmap.png; chart 19: 19_net_category_inflow_total.png).",
    f"5. **Investor demographics:** Among **{n_unique_investors:,}** unique investors, the **{top_age_grp}** age bracket is the largest segment at **{top_age_pct:.1f}%** (see chart 05: 05_age_group_pie.png).",
    f"6. **Geographic concentration:** **{top_state}** leads SIP volume at **{top_state_val:.2f} crore INR**, and T30 cities account for **{t30_share_pct:.1f}%** of total SIP value (see chart 08: 08_sip_by_state.png; chart 09: 09_t30_vs_b30_pie.png).",
    f"7. **Folio growth:** Industry folios expanded **{folio_multiple:.2f}x** from **{folio_start['total_folios_crore']:.2f} crore** ({folio_start['month'].strftime('%b %Y')}) to **{folio_end['total_folios_crore']:.2f} crore** ({folio_end['month'].strftime('%b %Y')}) (see chart 10: 10_folio_growth.png).",
    f"8. **Fund return correlation:** Across the top 10 equity funds by AUM, pairwise daily return correlations range from **{min_off_corr:.2f}** to **{max_off_corr:.2f}** (see chart 11: 11_equity_return_corr.png).",
    f"9. **Portfolio sector concentration:** **{top_sector}** is the largest aggregate equity holding sector at **{top_sector_pct:.1f}%** of total tracked market value (see chart 12: 12_sector_allocation_donut.png).",
    f"10. **Transaction mix:** **{top_tx_type}** transactions make up **{top_tx_pct:.1f}%** of all recorded investor transactions during Jan 2024–May 2025 (see chart 14: 14_tx_type_mix.png).",
]

display(Markdown("\n".join(findings)))

# %% [markdown]
# ## Data Limitations
#
# - **AUM snapshots:** `03_aum_by_fund_house.csv` contains only 9 snapshot dates across 2022–2025, so annual comparisons rely on the latest available snapshot in each year.
# - **Category inflows:** `05_category_inflows.csv` covers only 12 months (April 2024 – March 2025) and does not capture earlier market cycles.
# - **Irregular folio series:** `06_industry_folio_count.csv` has 21 irregular observation dates rather than uniform monthly intervals.
# - **Transaction window:** `08_investor_transactions.csv` spans only `2024-01-01` to `2025-05-30`.
# - **NAV vs benchmark divergence:** Fund NAVs in this dataset behave very differently from the benchmark indices, so direct index-vs-fund comparisons should be interpreted with care.
