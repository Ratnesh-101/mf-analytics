"""Build Final_Report.pdf and Presentation.pptx from processed project outputs."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "processed"
RAW_DIR = ROOT / "data" / "raw"
REPORTS_DIR = ROOT / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
DASHBOARD_DIR = ROOT / "dashboard"
FACTS_DIR = REPORTS_DIR / "facts"
ASI_OUT_DIR = ROOT / "asi" / "out"
SQL_SCHEMA_PATH = ROOT / "sql" / "schema.sql"
DB_PATH = ROOT / "data" / "db" / "bluestock_mf.db"

SCRIPTS_DIR = str(ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from recommender import RISK_MAP, recommend
from report_analytics import (
    DEFAULT_BENCHMARK_MAP,
    compute_cohorts,
    folio_split,
    fund_vs_own_benchmark,
    holdings_extras,
    house_summary,
    index_stats,
    investor_extras,
    map_benchmarks,
    reported_vs_computed,
    sip_gap_sensitivity,
)
from report_layout import (
    LIGHT_BG_PPT,
    MUTED_PPT,
    MUTED_RL,
    NAVY_HEX,
    NAVY_PPT,
    RED_HEX,
    RED_RL,
    TEAL_HEX,
    TEAL_PPT,
    TEAL_RL,
    TEXT_PPT,
    WHITE_PPT,
    BORDER_RL,
    _add_bullets,
    _add_picture_fit,
    _add_ppt_table,
    _add_slide_header,
    _bullet,
    _rl_callout,
    _rl_image,
    _rl_section,
    _rl_styles,
    _rl_table,
    _set_notes,
    _validate_slide_bounds,
    pdf_safe,
)

logger = logging.getLogger(__name__)

# Industry totals (December 2025) quoted from the project brief, not derived from the CSVs.
BRIEF_INDUSTRY_AUM_LC = 81
BRIEF_INDUSTRY_SCHEMES = 1908

AUTHENTICITY_QUOTE = (
    "NAV values are anchored to real historical values and simulated forward using realistic "
    "return/volatility parameters consistent with actual market behaviour. Investor transaction data "
    "is synthetically generated but uses real geographic, demographic, and behavioural distributions "
    "observed in the Indian MF market."
)
AUTHENTICITY_PLAIN = (
    "In the supplied data, NAVs are simulated forward from real anchor values and investor "
    "transactions are synthetically generated."
)
NOT_ADVICE = "Fund rankings and recommendations demonstrate the method; they are not investment advice."
# Power BI page exports: (file, page name, caption).
DASHBOARD_PAGES = [
    ("page1_industry_overview.png", "Industry Overview",
     "AUM and scheme count of the 10 tracked fund houses, latest SIP inflow and folio count, AUM trend and AUM by fund house."),
    ("page2_fund_performance.png", "Fund Performance",
     "Reported 3-year return vs risk, NAV vs benchmark, and the scorecard computed from simulated NAVs."),
    ("page3_investor_analytics.png", "Investor Analytics",
     "Synthetic transactions: amount by state, transaction-type split, average SIP by age group and monthly count."),
    ("page4_sip_market_trends.png", "SIP and Market Trends",
     "Monthly SIP inflow with Nifty 50 (supplied dataset), FY25 category inflow heatmap and top 5 categories."),
]


def require_file(path: Path) -> Path:
    """Ensure a required input file exists or raise a clear error."""
    if not path.exists():
        raise FileNotFoundError(f"Required input file not found: {path}")
    return path


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(require_file(path))


def _short_scheme(name: str, max_len: int = 38) -> str:
    clean = (
        str(name)
        .replace(" - Regular Plan - Growth", " (Reg)")
        .replace(" - Direct Plan - Growth", " (Dir)")
        .replace(" - Regular - Growth", " (Reg)")
        .replace(" - Direct - Growth", " (Dir)")
    )
    return clean if len(clean) <= max_len else clean[: max_len - 3] + "..."


_PRETTIFY_RE = re.compile(
    r"(?P<date>\b\d{4}-\d{2}(?:-\d{2})?\b)"
    r"|(?P<version>\bv?\d+(?:\.\d+){2,}\b)"
    r"|(?P<range>(?<![A-Za-z0-9_])\d+(?:\.\d+)?-\d+(?:\.\d+)?(?![A-Za-z0-9_]))"
    r"|(?P<pct>(?<![A-Za-z0-9_])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%)"
    r"|(?P<num>(?<![A-Za-z0-9_])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![A-Za-z0-9_]))"
)
_AMFI_PREFIX_RE = re.compile(
    r"(?:\bAMFI\b|\bcode\b|\bamfi_code\b|\bscheme_code\b)[:=\s#]*$",
    re.IGNORECASE,
)
_COUNT_NOUN_RE = re.compile(
    r"\s+(?:rows|raw\s+rows|cleaned\s+rows|investors|funds|schemes|tables|files|CSVs|months|days|records|positions|stocks|sectors)\b",
    re.IGNORECASE,
)


def _format_num_token(tok: str, suffix: str = "") -> str:
    raw = tok.replace(",", "")
    sign = "-" if raw.startswith("-") else ""
    unsigned = raw.lstrip("-")
    if "." in unsigned:
        int_part, dec_part = unsigned.split(".", 1)
        val = float(raw)
        if abs(val) >= 1000:
            if dec_part in ("0", "00"):
                return f"{sign}{int(int_part):,}"
            return f"{sign}{int(int_part):,}.{dec_part}"
        if dec_part in ("0", "00") and _COUNT_NOUN_RE.match(suffix):
            return f"{sign}{int(int_part)}"
        return tok
    ival = int(unsigned)
    if 1900 <= ival <= 2100 and "," not in tok:
        return tok
    if ival >= 1000:
        return f"{sign}{ival:,}"
    return tok


def prettify_numbers(text: str) -> str:
    """Format >=1000 numbers with thousands separators while preserving dates, years, IDs, ranges, and tokens."""
    def _repl(m: re.Match) -> str:
        if m.group("date") or m.group("version") or m.group("pct"):
            return m.group(0)
        if m.group("range"):
            parts = m.group("range").split("-")
            if float(parts[0]) >= 10000 or float(parts[1]) >= 10000:
                return f"{_format_num_token(parts[0])}-{_format_num_token(parts[1])}"
            return m.group(0)
        tok = m.group("num")
        prefix = text[max(0, m.start() - 25):m.start()]
        if "." not in tok and _AMFI_PREFIX_RE.search(prefix):
            return tok
        suffix = text[m.end():m.end() + 25]
        return _format_num_token(tok, suffix)

    return _PRETTIFY_RE.sub(_repl, str(text))


def _selftest_prettify() -> None:
    """Run unit assertions on prettify_numbers()."""
    cases = [
        ("451275.0 crore INR", "451,275 crore INR"),
        ("20623 rows", "20,623 rows"),
        ("87533 raw rows", "87,533 raw rows"),
        ("4803 investors", "4,803 investors"),
        ("1240.2", "1,240.2"),
        ("10996.89", "10,996.89"),
        ("2967.69", "2,967.69"),
        ("AMFI 148567", "AMFI 148567"),
        ("amfi_code 119094", "amfi_code 119094"),
        ("2024-01-01 to 2025-12", "2024-01-01 to 2025-12"),
        ("NIFTY 100 TRI and Midcap 150", "NIFTY 100 TRI and Midcap 150"),
        ("NIFTY100 NIFTY50 01_fund_master.csv v1.2.3", "NIFTY100 NIFTY50 01_fund_master.csv v1.2.3"),
        ("ages 26-35 and HHI 1500-2500", "ages 26-35 and HHI 1500-2500"),
        ("range 10000-25000", "range 10,000-25,000"),
        ("In 2024, 15.0% and 169.18%", "In 2024, 15.0% and 169.18%"),
        ("31,002.00 crore INR across 40.0 schemes", "31,002 crore INR across 40 schemes"),
    ]
    for src, expected in cases:
        got = prettify_numbers(src)
        assert got == expected, f"prettify_numbers({src!r}) == {got!r}, expected {expected!r}"
    print(f"_selftest_prettify: all {len(cases)} assertions passed.")


def _parse_cleaning_log(path: Path) -> dict:
    """Extract raw/cleaned row counts and validation totals from cleaning_log.md."""
    text = require_file(path).read_text(encoding="utf-8")
    sections = re.split(r"^##\s+", text, flags=re.MULTILINE)[1:]
    entries = []
    total_raw = 0
    total_cleaned = 0
    total_failures = 0

    for sec in sections:
        lines = [ln.strip() for ln in sec.splitlines() if ln.strip()]
        fname = lines[0]
        raw_m = re.search(r"-\s*Raw rows:\s*(\d+)", sec)
        clean_m = re.search(r"-\s*Cleaned rows:\s*(\d+)", sec)
        raw_n = int(raw_m.group(1)) if raw_m else 0
        clean_n = int(clean_m.group(1)) if clean_m else 0
        total_raw += raw_n
        total_cleaned += clean_n

        nulls_before = "none"
        nulls_after = "none"
        for ln in lines:
            if ln.startswith("- Nulls before file-specific rules:"):
                nulls_before = ln.split(":", 1)[1].strip()
            elif ln.startswith("- Nulls after cleaning:"):
                nulls_after = ln.split(":", 1)[1].strip()
            elif any(k in ln for k in ("Dropped", "dropped", "Flag ", "Unmapped", "Unparseable")):
                m = re.search(r":\s*(\d+)", ln)
                if m:
                    total_failures += int(m.group(1))

        entries.append(
            {
                "file": fname,
                "raw_rows": raw_n,
                "cleaned_rows": clean_n,
                "nulls_before": nulls_before,
                "nulls_after": nulls_after,
            }
        )

    ff_m = re.search(
        r"Calendar forward-fill summary:\s*original=(\d+),\s*filled=(\d+),\s*final=(\d+)",
        text,
    )
    return {
        "entries": entries,
        "total_raw_rows": total_raw,
        "total_cleaned_rows": total_cleaned,
        "total_validation_failures": total_failures,
        "nav_orig": int(ff_m.group(1)) if ff_m else 0,
        "nav_filled": int(ff_m.group(2)) if ff_m else 0,
        "nav_final": int(ff_m.group(3)) if ff_m else 0,
    }


def _cohort_rows(facts: dict) -> pd.DataFrame:
    """Year and half-year cohorts; a half identical to its whole year is shown once."""
    years, halves = facts["cohorts_year"].copy(), facts["cohorts_half"].copy()
    years["cohort"] = years["cohort"].astype(str)
    halves["cohort"] = halves["cohort"].astype(str)
    for i, y in years.iterrows():
        same = halves["cohort"].str.startswith(y["cohort"]) & (halves["n_investors"] == y["n_investors"])
        if same.any():
            half = halves.loc[same, "cohort"].iloc[0].split("-")[1]
            years.loc[i, "cohort"] = f"{y['cohort']} ({half} only)"
            halves = halves.loc[~same]
    return pd.concat([years, halves], ignore_index=True)


def _generate_extra_charts(scorecard: pd.DataFrame, var_df: pd.DataFrame) -> dict[str, Path]:
    """Generate two supplementary matplotlib charts under reports/charts/report_*.png."""
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]

    top10 = scorecard.sort_values("rank").head(10).iloc[::-1]
    p1 = CHARTS_DIR / "report_top10_scorecard.png"
    fig, ax = plt.subplots(figsize=(8.2, 4.2), dpi=160)
    labels = [_short_scheme(n, 34) for n in top10["scheme_name"]]
    bars = ax.barh(labels, top10["score"], color=TEAL_HEX, edgecolor=NAVY_HEX, linewidth=0.6)
    ax.set_xlim(0, 100)
    ax.set_xlabel("Composite Score (0-100)", fontsize=9.5, color=NAVY_HEX)
    ax.set_title("Top 10 Mutual Funds by Composite Score", fontsize=11, fontweight="bold", color=NAVY_HEX)
    ax.tick_params(axis="both", labelsize=8.5)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 1.0, bar.get_y() + bar.get_height() / 2, f"{w:.1f}", va="center", fontsize=8, color=NAVY_HEX)
    fig.tight_layout()
    fig.savefig(p1)
    plt.close(fig)

    top10_var = var_df.sort_values("var_rank").head(10).iloc[::-1]
    p2 = CHARTS_DIR / "report_var_top10.png"
    fig, ax = plt.subplots(figsize=(8.2, 4.2), dpi=160)
    vlabels = [_short_scheme(n, 34) for n in top10_var["scheme_name"]]
    y = range(len(vlabels))
    ax.barh([i + 0.18 for i in y], top10_var["var_95_pct"].abs(), height=0.34, label="95% Daily VaR (%)", color=NAVY_HEX)
    ax.barh([i - 0.18 for i in y], top10_var["cvar_95_pct"].abs(), height=0.34, label="95% Daily CVaR (%)", color=RED_HEX)
    ax.set_yticks(list(y))
    ax.set_yticklabels(vlabels, fontsize=8.5)
    ax.set_xlabel("Daily Tail Loss Magnitude (%)", fontsize=9.5, color=NAVY_HEX)
    ax.set_title("Top 10 Funds by 95% Daily VaR and CVaR", fontsize=11, fontweight="bold", color=NAVY_HEX)
    ax.legend(fontsize=8.5, loc="lower right")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(p2)
    plt.close(fig)

    return {"report_top10_scorecard": p1, "report_var_top10": p2}


def _compute_live_nav_metadata() -> dict:
    """Summarize data/raw/live_nav_all.csv metadata if present."""
    live_path = RAW_DIR / "live_nav_all.csv"
    if not live_path.exists():
        return {"present": False, "n_funds": 0, "total_rows": 0, "funds": []}
    live = pd.read_csv(live_path)
    live["date"] = pd.to_datetime(live["date"])
    live = live.sort_values(["scheme_code", "date"])
    grouped = live.groupby("scheme_code", sort=True)
    funds = []
    for code, grp in grouped:
        funds.append(
            {
                "scheme_code": int(code),
                "scheme_name": str(grp["scheme_name"].iloc[-1]),
                "fund_house": str(grp["fund_house"].iloc[-1]),
                "rows": int(len(grp)),
                "min_date": grp["date"].min().strftime("%Y-%m-%d"),
                "max_date": grp["date"].max().strftime("%Y-%m-%d"),
                "latest_nav": round(float(grp["nav"].iloc[-1]), 2),
            }
        )
    return {
        "present": True,
        "n_funds": len(funds),
        "total_rows": int(len(live)),
        "funds": funds,
    }


def _rolling_sharpe(nav_df: pd.DataFrame, scorecard: pd.DataFrame) -> pd.DataFrame:
    """90-day rolling Sharpe (Rf = 0, trading days) for the top 5 scorecard schemes."""
    top5_codes = scorecard.sort_values("rank").head(5)["amfi_code"].tolist()
    trading = nav_df.loc[(nav_df["is_filled"] == 0) & nav_df["amfi_code"].isin(top5_codes)]
    wide = trading.assign(date=pd.to_datetime(trading["date"])).pivot(
        index="date", columns="amfi_code", values="nav"
    ).sort_index()
    ret = wide[top5_codes].pct_change().dropna()
    return (ret.rolling(90).mean() / ret.rolling(90).std(ddof=1) * np.sqrt(252.0)).dropna()


def _plot_rolling_sharpe(nav_df: pd.DataFrame, scorecard: pd.DataFrame) -> Path:
    rs = _rolling_sharpe(nav_df, scorecard)
    names = scorecard.set_index("amfi_code")["scheme_name"]
    path = CHARTS_DIR / "report_rolling_sharpe.png"
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=160)
    for code in rs.columns:
        ax.plot(rs.index, rs[code], label=str(names[code]).split(" - ")[0], linewidth=1.2)
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set_title("Rolling 90-Day Sharpe Ratio (Rf = 0), Top 5 Ranked Funds", fontweight="bold", color=NAVY_HEX)
    ax.set_ylabel("Annualised Sharpe")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def _compute_rolling_sharpe_summary(nav_df: pd.DataFrame, scorecard: pd.DataFrame) -> dict:
    """Share of days the top-5 rolling Sharpe series sit below zero."""
    rs = _rolling_sharpe(nav_df, scorecard)
    below = (rs < 0).mean() * 100.0
    return {
        "window_days": 90,
        "rf_rate_pct": 0,
        "n_top_funds": int(rs.shape[1]),
        "overall_pct_days_below_zero": round(float((rs < 0).to_numpy().mean() * 100.0), 2),
        "per_fund": [
            {"amfi_code": int(code), "pct_days_below_zero": round(float(below[code]), 2)}
            for code in sorted(rs.columns)
        ],
    }


def collect_facts() -> dict:
    """Load all processed datasets, compute metrics at build time, and verify assets."""
    required_charts = {
        "benchmark_comparison": REPORTS_DIR / "benchmark_comparison.png",
        "01_nav_trend": CHARTS_DIR / "01_nav_trend.png",
        "02_aum_grouped_bar": CHARTS_DIR / "02_aum_grouped_bar.png",
        "03_sip_inflow_trend": CHARTS_DIR / "03_sip_inflow_trend.png",
        "04_category_inflow_heatmap": CHARTS_DIR / "04_category_inflow_heatmap.png",
        "05_age_group_pie": CHARTS_DIR / "05_age_group_pie.png",
        "06_sip_amount_by_age_box": CHARTS_DIR / "06_sip_amount_by_age_box.png",
        "07_gender_split_and_sip": CHARTS_DIR / "07_gender_split_and_sip.png",
        "08_sip_by_state": CHARTS_DIR / "08_sip_by_state.png",
        "09_t30_vs_b30_pie": CHARTS_DIR / "09_t30_vs_b30_pie.png",
        "10_folio_growth": CHARTS_DIR / "10_folio_growth.png",
        "11_equity_return_corr": CHARTS_DIR / "11_equity_return_corr.png",
        "12_sector_allocation_donut": CHARTS_DIR / "12_sector_allocation_donut.png",
        "13_sbi_aum_share": CHARTS_DIR / "13_sbi_aum_share.png",
        "14_tx_type_mix": CHARTS_DIR / "14_tx_type_mix.png",
        "15_monthly_tx_trend": CHARTS_DIR / "15_monthly_tx_trend.png",
        "16_sip_payment_mode": CHARTS_DIR / "16_sip_payment_mode.png",
        "17_kyc_by_city_tier": CHARTS_DIR / "17_kyc_by_city_tier.png",
        "18_expense_vs_cagr": CHARTS_DIR / "18_expense_vs_cagr.png",
        "19_net_category_inflow_total": CHARTS_DIR / "19_net_category_inflow_total.png",
    }
    for p in required_charts.values():
        require_file(p)
    require_file(REPORTS_DIR / "data_quality_summary.md")

    fund_master = _read_csv(DATA_DIR / "01_fund_master.csv")
    nav_df = _read_csv(DATA_DIR / "02_nav_history.csv")
    aum_df = _read_csv(DATA_DIR / "03_aum_by_fund_house.csv")
    sip_df = _read_csv(DATA_DIR / "04_monthly_sip_inflows.csv")
    cat_df = _read_csv(DATA_DIR / "05_category_inflows.csv")
    folio_df = _read_csv(DATA_DIR / "06_industry_folio_count.csv")
    perf_df = _read_csv(DATA_DIR / "07_scheme_performance.csv")
    tx_df = _read_csv(DATA_DIR / "08_investor_transactions.csv")
    hold_df = _read_csv(DATA_DIR / "09_portfolio_holdings.csv")
    bench_df = _read_csv(DATA_DIR / "10_benchmark_indices.csv")

    scorecard = _read_csv(DATA_DIR / "fund_scorecard.csv")
    alpha_beta = _read_csv(DATA_DIR / "alpha_beta.csv")
    tracking_err = _read_csv(DATA_DIR / "tracking_error.csv")
    var_df = _read_csv(DATA_DIR / "var_cvar_report.csv")
    sip_cont = _read_csv(DATA_DIR / "sip_continuity.csv")
    hhi_df = _read_csv(DATA_DIR / "sector_hhi.csv")

    extra_charts = _generate_extra_charts(scorecard, var_df)
    extra_charts["rolling_sharpe"] = _plot_rolling_sharpe(nav_df, scorecard)
    charts = {**required_charts, **extra_charts}

    schema_text = require_file(SQL_SCHEMA_PATH).read_text(encoding="utf-8")
    schema_tables = re.findall(r"CREATE\s+TABLE\s+(\w+)", schema_text, flags=re.IGNORECASE)
    cleaning = _parse_cleaning_log(REPORTS_DIR / "cleaning_log.md")

    datasets_summary = [
        ("01_fund_master.csv", fund_master, f"{fund_master['launch_date'].min()} to {fund_master['launch_date'].max()} (launch)"),
        ("02_nav_history.csv", nav_df, f"{nav_df['date'].min()} to {nav_df['date'].max()}"),
        ("03_aum_by_fund_house.csv", aum_df, f"{aum_df['date'].min()} to {aum_df['date'].max()} ({aum_df['date'].nunique()} dates)"),
        ("04_monthly_sip_inflows.csv", sip_df, f"{sip_df['month'].min()} to {sip_df['month'].max()} ({len(sip_df)} mos)"),
        ("05_category_inflows.csv", cat_df, f"{cat_df['month'].min()} to {cat_df['month'].max()} ({cat_df['month'].nunique()} mos)"),
        ("06_industry_folio_count.csv", folio_df, f"{folio_df['month'].min()} to {folio_df['month'].max()}"),
        ("07_scheme_performance.csv", perf_df, f"Snapshot ({len(perf_df)} schemes)"),
        ("08_investor_transactions.csv", tx_df, f"{tx_df['transaction_date'].min()} to {tx_df['transaction_date'].max()}"),
        ("09_portfolio_holdings.csv", hold_df, f"{hold_df['portfolio_date'].min()} (snapshot)"),
        ("10_benchmark_indices.csv", bench_df, f"{bench_df['date'].min()} to {bench_df['date'].max()}"),
    ]
    dataset_rows = [
        {"file": name, "rows": int(len(df)), "cols": int(len(df.columns)), "period": period}
        for name, df, period in datasets_summary
    ]

    # Market & AUM
    aum_latest_date = aum_df["date"].max()
    aum_earliest_date = aum_df["date"].min()
    aum_latest = aum_df[aum_df["date"] == aum_latest_date]
    aum_earliest = aum_df[aum_df["date"] == aum_earliest_date]
    total_aum_latest_lc = float(aum_latest["aum_lakh_crore"].sum())
    total_aum_earliest_lc = float(aum_earliest["aum_lakh_crore"].sum())
    sbi_latest_lc = float(aum_latest.loc[aum_latest["fund_house"] == "SBI Mutual Fund", "aum_lakh_crore"].sum())
    sbi_share_pct = (sbi_latest_lc / total_aum_latest_lc * 100.0) if total_aum_latest_lc else 0.0

    aum_snapshots = []
    for snap_date in sorted(aum_df["date"].unique()):
        sub = aum_df[aum_df["date"] == snap_date]
        tot = float(sub["aum_lakh_crore"].sum())
        sbi = float(sub.loc[sub["fund_house"] == "SBI Mutual Fund", "aum_lakh_crore"].sum())
        aum_snapshots.append(
            {
                "date": str(snap_date),
                "total_aum_lakh_crore_inr": round(tot, 2),
                "sbi_aum_lakh_crore_inr": round(sbi, 2),
                "sbi_share_pct": round((sbi / tot * 100.0) if tot else 0.0, 2),
            }
        )

    # SIP inflows
    sip_sorted = sip_df.sort_values("month")
    sip_peak_row = sip_df.loc[sip_df["sip_inflow_crore"].idxmax()]
    sip_first_row = sip_sorted.iloc[0]
    sip_last_row = sip_sorted.iloc[-1]
    sip_growth_pct = (
        (float(sip_last_row["sip_inflow_crore"]) / float(sip_first_row["sip_inflow_crore"]) - 1.0) * 100.0
    )

    # Folios
    folio_sp = folio_split(folio_df)
    folio_sorted = folio_df.sort_values("month")
    folio_first = folio_sorted.iloc[0]
    folio_last = folio_sorted.iloc[-1]
    folio_multiple = float(folio_last["total_folios_crore"]) / float(folio_first["total_folios_crore"])
    equity_folio_share_pct = (
        float(folio_last["equity_folios_crore"]) / float(folio_last["total_folios_crore"]) * 100.0
    )

    # Category inflows & holdings
    cat_totals = cat_df.groupby("category")["net_inflow_crore"].sum().sort_values(ascending=False)
    equity_cats = {
        "Large Cap", "Large & Mid Cap", "Mid Cap", "Small Cap", "Flexi Cap", "Multi Cap",
        "ELSS", "Value/Contra", "Sectoral/Thematic",
    }
    debt_cats = {"Liquid", "Short Duration", "Corporate Bond", "Gilt", "Debt"}
    eq_inflow = float(cat_totals[cat_totals.index.isin(equity_cats)].sum())
    debt_inflow = float(cat_totals[cat_totals.index.isin(debt_cats)].sum())
    pos_total_inflow = float(cat_totals[cat_totals > 0].sum())

    sector_mv = hold_df.groupby("sector")["market_value_cr"].sum().sort_values(ascending=False)
    total_hold_mv = float(hold_df["market_value_cr"].sum())
    sector_top5_mv_pct = {
        str(k): round(float(v / total_hold_mv * 100.0), 2)
        for k, v in sector_mv.head(5).items()
    }
    hold_ext = holdings_extras(hold_df)

    # Demographics, transactions, cohorts
    tx_by_type = tx_df["transaction_type"].value_counts()
    sip_tx_only = tx_df[tx_df["transaction_type"] == "SIP"]
    state_sip = sip_tx_only.groupby("state")["amount_inr"].sum().sort_values(ascending=False)
    age_counts = tx_df["age_group"].value_counts()
    gender_counts = tx_df["gender"].value_counts()
    t30_b30_counts = tx_df["city_tier"].value_counts()
    t30_b30_sip_amt = sip_tx_only.groupby("city_tier")["amount_inr"].sum()
    sip_amt_total = float(t30_b30_sip_amt.sum())
    pay_counts = tx_df["payment_mode"].value_counts()
    kyc_verified_pct = float((tx_df["kyc_status"] == "Verified").mean() * 100.0)
    inv_ext = investor_extras(tx_df)

    fund_names = fund_master.set_index("amfi_code")["scheme_name"]
    cohorts = compute_cohorts(tx_df, fund_names)
    cohorts_year = cohorts["year"]
    cohorts_half = cohorts["half"]

    # Scorecard, benchmarks, house summary, reported vs computed
    top10_scorecard = scorecard.sort_values("rank").head(10).copy()
    bottom3_scorecard = scorecard.sort_values("rank", ascending=False).head(3).copy()
    sharpe_top3 = scorecard.sort_values("sharpe", ascending=False).head(3).copy()
    top_fund = top10_scorecard.iloc[0]
    te_min = float(tracking_err["tracking_error_pct"].min())
    te_max = float(tracking_err["tracking_error_pct"].max())

    idx_stats_df = index_stats(bench_df)
    fm_mapped = map_benchmarks(fund_master)
    unmapped_df = fm_mapped[fm_mapped["index_name"].isna()][["scheme_name", "benchmark"]]
    unmapped_funds = [
        {"scheme_name": str(r["scheme_name"]), "benchmark": str(r["benchmark"])}
        for _, r in unmapped_df.iterrows()
    ]
    fvb = fund_vs_own_benchmark(scorecard, fm_mapped, idx_stats_df)
    fvb_per = fvb["per_fund"]
    fvb_mapped = fvb_per[fvb_per["index_name"].notna()]
    fvb_overall_n = int(len(fvb_mapped))
    fvb_overall_beat = int(fvb_mapped["beat"].sum())
    fvb_overall_beat_pct = round(fvb_overall_beat / fvb_overall_n * 100.0, 2) if fvb_overall_n else 0.0

    house_sum_df = house_summary(fund_master, scorecard, aum_df)
    rep_vs_comp = reported_vs_computed(scorecard, perf_df)

    # Risk: VaR, HHI, rolling Sharpe
    top10_var = var_df.sort_values("var_rank").head(10).copy()
    worst_var_fund = top10_var.iloc[0]
    hhi_sorted = hhi_df.sort_values("hhi_sector", ascending=False)
    most_conc = hhi_sorted.iloc[0]
    least_conc = hhi_sorted.iloc[-1]
    hhi_bands = {str(k): int(v) for k, v in hhi_df["band"].value_counts().items()}
    rolling_sharpe_summary = _compute_rolling_sharpe_summary(nav_df, scorecard)

    # SIP continuity & sensitivity
    n_sip_investors = len(sip_cont)
    at_risk_default = int(sip_cont["at_risk"].sum())
    at_risk_default_pct = at_risk_default / n_sip_investors * 100.0 if n_sip_investors else 0.0
    same_day_gap_count = int((sip_cont["avg_gap_days"] == 0).sum())
    sip_sens_df = sip_gap_sensitivity(sip_cont)
    sip_sensitivity = [
        {
            "threshold_days": int(r["threshold_days"]),
            "at_risk_count": int(r["investors_flagged"]),
            "at_risk_pct": float(r["pct_of_eligible"]),
        }
        for _, r in sip_sens_df.iterrows()
    ]

    # Recommender
    rec_tables = {
        level: recommend(level, top_n=3)
        for level in ["Low", "Moderate", "High"]
    }

    # Caveats & benchmark vs fund behaviour
    nav_dates = pd.to_datetime(nav_df["date"])
    nav_years = float((nav_dates.max() - nav_dates.min()).days / 365.25)
    median_abs_beta = float(alpha_beta["beta"].abs().median())
    median_r2 = float(alpha_beta["r_squared"].median())

    nifty50 = bench_df[bench_df["index_name"] == "NIFTY50"].copy()
    nifty50["dt"] = pd.to_datetime(nifty50["date"])
    nifty50 = nifty50.sort_values("dt")
    nifty50["year"] = nifty50["dt"].dt.year
    nifty50_yearly_returns_pct = {}
    for yr, grp in nifty50.groupby("year"):
        ret = (float(grp["close_value"].iloc[-1]) / float(grp["close_value"].iloc[0]) - 1.0) * 100.0
        nifty50_yearly_returns_pct[str(int(yr))] = round(ret, 2)

    n50_2024 = nifty50[nifty50["year"] == 2024].copy()
    if len(n50_2024):
        dd_2024 = (n50_2024["close_value"] / n50_2024["close_value"].cummax() - 1.0) * 100.0
        nifty50_2024_peak_to_trough_pct = round(float(dd_2024.min()), 2)
    else:
        nifty50_2024_peak_to_trough_pct = 0.0

    n50_row = idx_stats_df.loc[idx_stats_df["index_name"] == "NIFTY50"].iloc[0]
    n50_3yr_total_pct = float(n50_row["total_return_3yr_pct"])
    n50_3yr_cagr_pct = float(n50_row["cagr_3yr_pct"])

    n100_row = idx_stats_df.loc[idx_stats_df["index_name"] == "NIFTY100"]
    nifty100_3yr_total_pct = float(n100_row["total_return_3yr_pct"].iloc[0]) if len(n100_row) else 0.0
    top5_cagr_mean = float(scorecard.sort_values("rank").head(5)["cagr_3yr_pct"].mean())

    # SQLite DB counts
    db_counts = []
    db_exists = DB_PATH.exists()
    if db_exists:
        conn = sqlite3.connect(DB_PATH)
        try:
            cur = conn.cursor()
            for tbl in schema_tables:
                cur.execute(f"SELECT COUNT(*) FROM {tbl}")
                db_counts.append({"table": tbl, "rows": int(cur.fetchone()[0])})
        finally:
            conn.close()

    live_nav_meta = _compute_live_nav_metadata()

    return {
        "today_str": date.today().strftime("%B %d, %Y"),
        "team": ["Ratnesh Singh"],
        "charts": charts,
        "schema_tables": schema_tables,
        "cleaning": cleaning,
        "dataset_rows": dataset_rows,
        "live_nav_meta": live_nav_meta,
        "nav_filled_actual": int((nav_df["is_filled"] == 1).sum()),
        "nav_orig_actual": int((nav_df["is_filled"] == 0).sum()),
        "nav_total_actual": int(len(nav_df)),
        "nav_n_funds": int(nav_df["amfi_code"].nunique()),
        "nav_master_n_funds": int(fund_master["amfi_code"].nunique()),
        "nav_min_date": str(nav_df["date"].min()),
        "nav_max_date": str(nav_df["date"].max()),
        "nav_years": nav_years,
        "aum_n_dates": int(aum_df["date"].nunique()),
        "aum_n_houses": int(aum_latest["fund_house"].nunique()),
        "aum_latest_schemes": int(aum_latest["num_schemes"].sum()),
        "aum_earliest_date": str(aum_earliest_date),
        "aum_latest_date": str(aum_latest_date),
        "total_aum_earliest_lc": total_aum_earliest_lc,
        "total_aum_latest_lc": total_aum_latest_lc,
        "sbi_latest_lc": sbi_latest_lc,
        "sbi_share_pct": sbi_share_pct,
        "aum_snapshots": aum_snapshots,
        "sip_peak_crore": float(sip_peak_row["sip_inflow_crore"]),
        "sip_peak_month": str(sip_peak_row["month"]),
        "sip_first_crore": float(sip_first_row["sip_inflow_crore"]),
        "sip_first_month": str(sip_first_row["month"]),
        "sip_last_crore": float(sip_last_row["sip_inflow_crore"]),
        "sip_last_month": str(sip_last_row["month"]),
        "sip_growth_pct": sip_growth_pct,
        "sip_last_accounts_crore": float(sip_last_row["active_sip_accounts_crore"]),
        "sip_last_aum_lc": float(sip_last_row["sip_aum_lakh_crore"]),
        "folio_first_crore": float(folio_first["total_folios_crore"]),
        "folio_first_month": str(folio_first["month"]),
        "folio_last_crore": float(folio_last["total_folios_crore"]),
        "folio_last_month": str(folio_last["month"]),
        "folio_multiple": folio_multiple,
        "equity_folio_share_pct": equity_folio_share_pct,
        "folio_split": folio_sp,
        "nifty50_yearly_returns_pct": nifty50_yearly_returns_pct,
        "nifty50_2024_peak_to_trough_pct": nifty50_2024_peak_to_trough_pct,
        "cat_n_months": int(cat_df["month"].nunique()),
        "cat_min_month": str(cat_df["month"].min()),
        "cat_max_month": str(cat_df["month"].max()),
        "cat_totals": {str(k): round(float(v), 2) for k, v in cat_totals.items()},
        "cat_top_name": str(cat_totals.index[0]),
        "cat_top_crore": float(cat_totals.iloc[0]),
        "cat_bottom_name": str(cat_totals.index[-1]),
        "cat_bottom_crore": float(cat_totals.iloc[-1]),
        "eq_inflow_crore": round(eq_inflow, 2),
        "debt_inflow_crore": round(debt_inflow, 2),
        "eq_flow_share_of_pos_pct": round((eq_inflow / pos_total_inflow * 100.0) if pos_total_inflow else 0.0, 2),
        "hold_rows": int(len(hold_df)),
        "hold_stocks": int(hold_df["stock_symbol"].nunique()),
        "hold_sectors": int(hold_df["sector"].nunique()),
        "hold_top_sector": str(sector_mv.index[0]),
        "sector_top5_mv_pct": sector_top5_mv_pct,
        "holdings_extras": hold_ext,
        "tx_count": int(len(tx_df)),
        "tx_unique_investors": int(tx_df["investor_id"].nunique()),
        "tx_min_date": str(tx_df["transaction_date"].min()),
        "tx_max_date": str(tx_df["transaction_date"].max()),
        "tx_total_crore": float(tx_df["amount_inr"].sum() / 1e7),
        "tx_sip_pct": float(tx_by_type.get("SIP", 0) / len(tx_df) * 100.0),
        "tx_lumpsum_pct": float(tx_by_type.get("Lumpsum", 0) / len(tx_df) * 100.0),
        "tx_redemption_pct": float(tx_by_type.get("Redemption", 0) / len(tx_df) * 100.0),
        "age_share_pct": {str(k): round(float(v / len(tx_df) * 100.0), 2) for k, v in age_counts.items()},
        "gender_share_pct": {str(k): round(float(v / len(tx_df) * 100.0), 2) for k, v in gender_counts.items()},
        "top_age_group": str(age_counts.index[0]),
        "top_age_pct": float(age_counts.iloc[0] / len(tx_df) * 100.0),
        "top_sip_state": str(state_sip.index[0]),
        "top_sip_state_crore": float(state_sip.iloc[0] / 1e7),
        "top5_states_sip": [
            {"state": str(k), "sip_crore_inr": round(float(v / 1e7), 2)}
            for k, v in state_sip.head(5).items()
        ],
        "t30_pct": float(t30_b30_counts.get("T30", 0) / len(tx_df) * 100.0),
        "b30_pct": float(t30_b30_counts.get("B30", 0) / len(tx_df) * 100.0),
        "t30_sip_amt_pct": round(float(t30_b30_sip_amt.get("T30", 0) / sip_amt_total * 100.0) if sip_amt_total else 0.0, 2),
        "b30_sip_amt_pct": round(float(t30_b30_sip_amt.get("B30", 0) / sip_amt_total * 100.0) if sip_amt_total else 0.0, 2),
        "top_payment_mode": str(pay_counts.index[0]),
        "top_payment_pct": float(pay_counts.iloc[0] / len(tx_df) * 100.0),
        "kyc_verified_pct": kyc_verified_pct,
        "investor_extras": inv_ext,
        "cohorts_year": cohorts_year,
        "cohorts_half": cohorts_half,
        "scorecard_all": scorecard,
        "top10_scorecard": top10_scorecard,
        "bottom3_scorecard": bottom3_scorecard,
        "sharpe_top3": sharpe_top3,
        "avg_expense_ratio_pct": round(float(fund_master["expense_ratio_pct"].mean()), 2),
        "top_fund": top_fund,
        "house_summary": house_sum_df,
        "reported_vs_computed": rep_vs_comp,
        "index_stats": idx_stats_df,
        "fvb_by_benchmark": fvb["by_benchmark"],
        "fvb_overall_n": fvb_overall_n,
        "fvb_overall_beat": fvb_overall_beat,
        "fvb_overall_beat_pct": fvb_overall_beat_pct,
        "unmapped_funds": unmapped_funds,
        "tracking_err": tracking_err,
        "te_min": te_min,
        "te_max": te_max,
        "top10_var": top10_var,
        "worst_var_fund": worst_var_fund,
        "hhi_n_funds": int(len(hhi_df)),
        "most_conc": most_conc,
        "least_conc": least_conc,
        "hhi_bands": hhi_bands,
        "rolling_sharpe_summary": rolling_sharpe_summary,
        "n_sip_investors": n_sip_investors,
        "at_risk_default": at_risk_default,
        "at_risk_default_pct": at_risk_default_pct,
        "sip_median_gap": float(sip_cont["avg_gap_days"].median()),
        "same_day_gap_count": same_day_gap_count,
        "sip_sensitivity": sip_sensitivity,
        "rec_tables": rec_tables,
        "median_abs_beta": median_abs_beta,
        "median_r2": median_r2,
        "n50_3yr_cagr_pct": n50_3yr_cagr_pct,
        "n50_3yr_total_pct": n50_3yr_total_pct,
        "nifty100_3yr_total_pct": nifty100_3yr_total_pct,
        "top5_cagr_mean": top5_cagr_mean,
        "db_exists": db_exists,
        "db_counts": db_counts,
    }


def _to_jsonable(obj: Any) -> Any:
    """Recursively convert pandas/numpy objects to native JSON types rounded to 2 dp."""
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return round(float(obj), 2)
    if isinstance(obj, dict):
        return {str(k): _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        return _to_jsonable(obj.to_dict("records"))
    if isinstance(obj, pd.Series):
        return _to_jsonable(obj.to_dict())
    if isinstance(obj, Path):
        return str(obj)
    return obj


def _external_inputs_list(facts: dict) -> list[dict]:
    """Build structured external_inputs provenance entries from computed facts."""
    live = facts["live_nav_meta"]
    unmapped_str = ", ".join(
        f"{u['scheme_name']} ({u['benchmark']})" for u in facts["unmapped_funds"]
    )
    return [
        {
            "item": "Industry totals, December 2025 (project brief)",
            "value": f"{BRIEF_INDUSTRY_AUM_LC} lakh crore INR AUM across {BRIEF_INDUSTRY_SCHEMES:,} schemes",
            "why": f"Context only. The AUM file covers {facts['aum_n_houses']} tracked fund houses ({facts['aum_latest_schemes']:,} schemes).",
        },
        {
            "item": "Live mfapi.in NAV pull (data/raw/live_nav_all.csv)",
            "value": {
                "n_funds": live["n_funds"],
                "total_rows": live["total_rows"],
                "funds": live["funds"],
                "scheme_renames_note": "Old scheme names in 01_fund_master.csv map to current API scheme names in live_nav_all.csv",
            },
            "why": "Used only for live-feed validation and scheme rename verification; NOT used in any analytics table.",
        },
        {
            "item": "Risk-free rate (Rf)",
            "value": "6.5% per annum",
            "why": "Set by project brief for scorecard Sharpe, Sortino, and Jensen alpha. The fund recommender and the rolling Sharpe chart use Rf = 0.",
        },
        {
            "item": "Trading days per year",
            "value": 252,
            "why": "Standard annualisation convention for volatility, Sharpe, Sortino, alpha, and tracking error.",
        },
        {
            "item": "Sector HHI concentration bands",
            "value": "<1500 Unconcentrated, 1500-2500 Moderate, >2500 Concentrated",
            "why": "Rule-of-thumb thresholds adapted from antitrust market concentration guidelines.",
        },
        {
            "item": "T30 / B30 city-tier definition",
            "value": "T30 = Top 30 cities by mutual fund AUM; B30 = Beyond Top 30 cities",
            "why": "SEBI regulatory classification for geographic retail penetration.",
        },
        {
            "item": "Benchmark mapping (fund_master.benchmark -> index_name)",
            "value": {
                "mapping": DEFAULT_BENCHMARK_MAP,
                "unmapped_count": len(facts["unmapped_funds"]),
                "unmapped_funds": unmapped_str,
            },
            "why": "Links scheme benchmarks in 01_fund_master.csv to indices in 10_benchmark_indices.csv; 3 funds lack a matching index.",
        },
    ]


def dump_facts(facts: dict, out_dir: Path = FACTS_DIR) -> list[Path]:
    """Write the 14 section facts JSON files under reports/facts/<key>.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tf = facts["top_fund"]
    wf = facts["worst_var_fund"]
    mc = facts["most_conc"]
    lc = facts["least_conc"]

    headline_items = [
        {
            "topic": "Dataset scale",
            "value_text": f"{len(facts['dataset_rows'])} CSVs, {facts['cleaning']['total_raw_rows']:,} raw rows, {facts['nav_n_funds']} schemes ({facts['nav_min_date']} to {facts['nav_max_date']}), {facts['tx_count']:,} transactions.",
        },
        {
            "topic": "Tracked AUM and SBI share",
            "value_text": f"SBI Mutual Fund holds {facts['sbi_latest_lc']:.2f} lakh crore INR ({facts['sbi_share_pct']:.2f}% of {facts['total_aum_latest_lc']:.2f} lakh crore INR across {facts['aum_n_houses']} tracked fund houses on {facts['aum_latest_date']}). The project brief puts the industry at {BRIEF_INDUSTRY_AUM_LC} lakh crore INR across {BRIEF_INDUSTRY_SCHEMES:,} schemes (December 2025).",
        },
        {
            "topic": "SIP and folio expansion",
            "value_text": f"Monthly SIPs hit {facts['sip_peak_crore']:,.2f} crore INR in {facts['sip_peak_month']} (+{facts['sip_growth_pct']:.2f}%); folios grew {facts['folio_multiple']:.2f}x to {facts['folio_last_crore']:.2f} crore ({facts['equity_folio_share_pct']:.2f}% equity).",
        },
        {
            "topic": "Top scorecard fund",
            "value_text": f"{tf['scheme_name']} ranks #1 (score {tf['score']:.2f}/100, 3-yr CAGR {tf['cagr_3yr_pct']:.2f}%, Sharpe {tf['sharpe']:.2f}).",
        },
        {
            "topic": "Tail risk and sector concentration",
            "value_text": f"{wf['scheme_name']} has the steepest 95% daily VaR ({wf['var_95_pct']:.2f}%) and CVaR ({wf['cvar_95_pct']:.2f}%); sector HHI ranges from {lc['hhi_sector']:.2f} to {mc['hhi_sector']:.2f}.",
        },
        {
            "topic": "SIP continuity and benchmark caveat",
            "value_text": f"{facts['at_risk_default']:,} of {facts['n_sip_investors']:,} SIP investors ({facts['at_risk_default_pct']:.2f}%) exceed the 35-day gap threshold (median gap {facts['sip_median_gap']:.2f} days); median |beta| is {facts['median_abs_beta']:.2f}.",
        },
    ]

    top10_sc_cols = ["rank", "scheme_name", "category", "cagr_3yr_pct", "sharpe", "alpha_annual_pct", "expense_ratio_pct", "max_drawdown_pct", "score"]
    bottom3_sc_cols = ["rank", "scheme_name", "category", "cagr_3yr_pct", "sharpe", "score"]
    sharpe_cols = ["rank", "scheme_name", "sharpe", "cagr_3yr_pct"]
    var_cols = ["var_rank", "scheme_name", "category", "var_95_pct", "cvar_95_pct", "var_99_pct", "worst_day_pct"]

    payloads: dict[str, dict] = {
        "exec_summary": {
            "headline": headline_items,
            "charts": {},
        },
        "data_sources": {
            "files": [
                {
                    "file": r["file"],
                    "rows": r["rows"],
                    "columns": r["cols"],
                    "period": r["period"],
                }
                for r in facts["dataset_rows"]
            ],
            "external_inputs": _external_inputs_list(facts),
            "database_tables": facts["db_counts"],
            "nav_rows_split": {"raw": facts["nav_orig_actual"], "forward_filled": facts["nav_filled_actual"]},
            "schema_tables": facts["schema_tables"],
            "charts": {},
        },
        "data_quality": {
            "total_raw_rows": facts["cleaning"]["total_raw_rows"],
            "total_cleaned_rows": facts["cleaning"]["total_cleaned_rows"],
            "total_validation_failures": facts["cleaning"]["total_validation_failures"],
            "per_file": facts["cleaning"]["entries"],
            "nav_forward_fill": {
                "original_rows": facts["nav_orig_actual"],
                "filled_rows": facts["nav_filled_actual"],
                "final_rows": facts["nav_total_actual"],
            },
            "cross_file_amfi_codes": {
                "fund_master_unique": facts["nav_master_n_funds"],
                "nav_history_unique": facts["nav_n_funds"],
            },
            "expected_nulls_note": "Only 12 initial months of yoy_growth_pct in 04_monthly_sip_inflows.csv remain null.",
            "charts": {},
        },
        "market_trends": {
            "aum_scope": f"{facts['aum_n_houses']} tracked fund houses only",
            "tracked_fund_houses": facts["aum_n_houses"],
            "tracked_schemes_latest": facts["aum_latest_schemes"],
            "brief_industry_aum_lakh_crore_inr": BRIEF_INDUSTRY_AUM_LC,
            "brief_industry_schemes": BRIEF_INDUSTRY_SCHEMES,
            "index_returns_scope": "in the supplied dataset",
            "aum_snapshots": facts["aum_snapshots"],
            "aum_earliest_date": facts["aum_earliest_date"],
            "aum_latest_date": facts["aum_latest_date"],
            "total_aum_earliest_lakh_crore_inr": facts["total_aum_earliest_lc"],
            "total_aum_latest_lakh_crore_inr": facts["total_aum_latest_lc"],
            "sbi_latest_lakh_crore_inr": facts["sbi_latest_lc"],
            "sbi_share_pct": facts["sbi_share_pct"],
            "top5_fund_houses": facts["house_summary"].head(5),
            "sip_first_month": facts["sip_first_month"],
            "sip_first_crore_inr": facts["sip_first_crore"],
            "sip_last_month": facts["sip_last_month"],
            "sip_last_crore_inr": facts["sip_last_crore"],
            "sip_ath_month": facts["sip_peak_month"],
            "sip_ath_crore_inr": facts["sip_peak_crore"],
            "sip_growth_pct": facts["sip_growth_pct"],
            "sip_last_accounts_crore": facts["sip_last_accounts_crore"],
            "sip_last_aum_lakh_crore_inr": facts["sip_last_aum_lc"],
            "folio_split": facts["folio_split"],
            "nifty50_yearly_returns_pct": facts["nifty50_yearly_returns_pct"],
            "nifty50_2024_peak_to_trough_pct": facts["nifty50_2024_peak_to_trough_pct"],
            "charts": {
                "01_nav_trend": "NAV trajectory across tracked schemes",
                "02_aum_grouped_bar": "Fund house AUM across snapshot dates",
                "13_sbi_aum_share": "SBI Mutual Fund share of AUM across 10 tracked fund houses",
                "03_sip_inflow_trend": "Monthly industry SIP inflows",
                "10_folio_growth": "Industry folio expansion over time",
            },
        },
        "flows_composition": {
            "cat_n_months": facts["cat_n_months"],
            "cat_min_month": facts["cat_min_month"],
            "cat_max_month": facts["cat_max_month"],
            "category_inflow_totals_crore_inr": facts["cat_totals"],
            "top_category": facts["cat_top_name"],
            "top_category_crore_inr": facts["cat_top_crore"],
            "bottom_category": facts["cat_bottom_name"],
            "bottom_category_crore_inr": facts["cat_bottom_crore"],
            "equity_inflow_crore_inr": facts["eq_inflow_crore"],
            "debt_inflow_crore_inr": facts["debt_inflow_crore"],
            "equity_share_of_positive_inflows_pct": facts["eq_flow_share_of_pos_pct"],
            "holdings_rows": facts["hold_rows"],
            "distinct_stocks": facts["hold_stocks"],
            "distinct_sectors": facts["hold_sectors"],
            "top_sector": facts["hold_top_sector"],
            "top5_sectors_market_value_pct": facts["sector_top5_mv_pct"],
            "holdings_extras": facts["holdings_extras"],
            "charts": {
                "04_category_inflow_heatmap": "Monthly net inflows by category",
                "19_net_category_inflow_total": "Cumulative net inflows by category",
                "12_sector_allocation_donut": "Portfolio sector allocation share",
            },
        },
        "investors_geo": {
            "tx_count": facts["tx_count"],
            "unique_investors": facts["tx_unique_investors"],
            "tx_min_date": facts["tx_min_date"],
            "tx_max_date": facts["tx_max_date"],
            "tx_total_crore_inr": facts["tx_total_crore"],
            "tx_type_share_pct": {
                "SIP": facts["tx_sip_pct"],
                "Lumpsum": facts["tx_lumpsum_pct"],
                "Redemption": facts["tx_redemption_pct"],
            },
            "age_group_share_pct": facts["age_share_pct"],
            "gender_share_pct": facts["gender_share_pct"],
            "t30_b30_tx_share_pct": {"T30": facts["t30_pct"], "B30": facts["b30_pct"]},
            "t30_b30_sip_amount_share_pct": {"T30": facts["t30_sip_amt_pct"], "B30": facts["b30_sip_amt_pct"]},
            "top5_states_by_sip_crore_inr": facts["top5_states_sip"],
            "kyc_verified_pct": facts["kyc_verified_pct"],
            "investor_extras": facts["investor_extras"],
            "charts": {
                "05_age_group_pie": "Transaction share by age group",
                "06_sip_amount_by_age_box": "SIP amount dispersion by age group",
                "08_sip_by_state": "SIP volume across top states",
                "09_t30_vs_b30_pie": "T30 vs B30 city-tier split",
                "14_tx_type_mix": "Transaction type mix",
                "16_sip_payment_mode": "SIP payment mode distribution",
                "17_kyc_by_city_tier": "KYC status by city tier",
            },
        },
        "performance": {
            "scorecard_weights_pct": {
                "cagr_3yr": 30,
                "sharpe": 25,
                "alpha_annual": 20,
                "inverse_expense_ratio": 15,
                "inverse_max_drawdown": 10,
            },
            "rf_rate_pct": 6.5,
            "top10_funds": facts["top10_scorecard"][top10_sc_cols],
            "bottom3_funds": facts["bottom3_scorecard"][bottom3_sc_cols],
            "house_summary": facts["house_summary"],
            "reported_vs_computed": facts["reported_vs_computed"],
            "best_3yr_cagr": {
                "scheme_name": str(facts["scorecard_all"].sort_values("cagr_3yr_pct", ascending=False).iloc[0]["scheme_name"]),
                "cagr_3yr_pct": float(facts["scorecard_all"]["cagr_3yr_pct"].max()),
            },
            "worst_3yr_cagr": {
                "scheme_name": str(facts["scorecard_all"].sort_values("cagr_3yr_pct", ascending=True).iloc[0]["scheme_name"]),
                "cagr_3yr_pct": float(facts["scorecard_all"]["cagr_3yr_pct"].min()),
            },
            "sharpe_top3": facts["sharpe_top3"][sharpe_cols],
            "avg_expense_ratio_pct": facts["avg_expense_ratio_pct"],
            "tracking_error_min_pct": facts["te_min"],
            "tracking_error_max_pct": facts["te_max"],
            "charts": {
                "report_top10_scorecard": "Top 10 mutual funds by composite score",
                "18_expense_vs_cagr": "Expense ratio vs 3-year CAGR across schemes",
            },
        },
        "benchmarks": {
            "index_stats": facts["index_stats"],
            "fund_vs_own_benchmark_by_group": facts["fvb_by_benchmark"],
            "overall_mapped_funds_count": facts["fvb_overall_n"],
            "overall_beating_count": facts["fvb_overall_beat"],
            "overall_beating_pct": facts["fvb_overall_beat_pct"],
            "unmapped_funds": facts["unmapped_funds"],
            "tracking_error_largest5": facts["tracking_err"].nlargest(5, "tracking_error_pct"),
            "nifty50_3yr_total_return_pct": facts["n50_3yr_total_pct"],
            "nifty100_3yr_total_return_pct": facts["nifty100_3yr_total_pct"],
            "top5_funds_avg_3yr_cagr_pct": facts["top5_cagr_mean"],
            "median_abs_beta": facts["median_abs_beta"],
            "median_r_squared": facts["median_r2"],
            "charts": {
                "benchmark_comparison": "Top-5 funds vs NIFTY50 and NIFTY100",
            },
        },
        "risk": {
            "top10_var_cvar": facts["top10_var"][var_cols],
            "worst_day_fund": {
                "scheme_name": str(wf["scheme_name"]),
                "worst_day_pct": float(wf["worst_day_pct"]),
                "var_95_pct": float(wf["var_95_pct"]),
                "cvar_95_pct": float(wf["cvar_95_pct"]),
            },
            "hhi_n_funds": facts["hhi_n_funds"],
            "hhi_band_counts": facts["hhi_bands"],
            "hhi_most_concentrated": {
                "scheme_name": str(mc["scheme_name"]),
                "hhi_sector": float(mc["hhi_sector"]),
                "top_sector": str(mc["top_sector"]),
                "top_sector_weight_pct": float(mc["top_sector_weight"]),
            },
            "hhi_least_concentrated": {
                "scheme_name": str(lc["scheme_name"]),
                "hhi_sector": float(lc["hhi_sector"]),
                "top_sector": str(lc["top_sector"]),
                "top_sector_weight_pct": float(lc["top_sector_weight"]),
            },
            "rolling_sharpe_summary": facts["rolling_sharpe_summary"],
            "charts": {
                "report_var_top10": "Daily 95% VaR and CVaR magnitudes for riskiest funds",
                "rolling_sharpe": "Rolling 90-day Sharpe ratio across top-ranked schemes",
            },
        },
        "behaviour": {
            "cohorts_year": facts["cohorts_year"],
            "cohorts_half": facts["cohorts_half"],
            "n_sip_investors": facts["n_sip_investors"],
            "at_risk_default_count": facts["at_risk_default"],
            "at_risk_default_pct": facts["at_risk_default_pct"],
            "sip_median_gap_days": facts["sip_median_gap"],
            "same_day_gap_count": facts["same_day_gap_count"],
            "sip_gap_sensitivity": facts["sip_sensitivity"],
            "investor_behaviour_extras": {
                "mean_sip_by_payment_mode": facts["investor_extras"]["mean_sip_by_payment_mode"],
                "kyc_pending_pct_overall": facts["investor_extras"]["kyc_pending_pct_overall"],
                "kyc_pending_pct_by_city_tier": facts["investor_extras"]["kyc_pending_pct_by_city_tier"],
                "median_income_by_age_group": facts["investor_extras"]["median_income_by_age_group"],
            },
            "charts": {
                "15_monthly_tx_trend": "Monthly investor transaction trend",
            },
        },
        "recommender": {
            "risk_mapping": RISK_MAP,
            "ranking_criterion": "Sharpe ratio (Rf = 0)",
            "scorecard_rf_rate_pct": 6.5,
            "recommendations": {
                level: facts["rec_tables"][level][["pick", "scheme_name", "risk_grade", "sharpe", "cagr_3yr_pct", "expense_ratio_pct", "max_drawdown_pct"]]
                for level in ["Low", "Moderate", "High"]
            },
            "charts": {},
        },
        "limitations": {
            "caveats": [
                {"topic": "NAV history length", "fact": f"{facts['nav_years']:.2f} years ({facts['nav_min_date']} to {facts['nav_max_date']}), so 5-year CAGR cannot be computed from NAVs."},
                {"topic": "Data authenticity (project brief)", "fact": AUTHENTICITY_PLAIN},
                {"topic": "AUM coverage", "fact": f"AUM covers {facts['aum_n_houses']} tracked fund houses only; the project brief puts the industry at {BRIEF_INDUSTRY_AUM_LC} lakh crore INR across {BRIEF_INDUSTRY_SCHEMES:,} schemes (December 2025)."},
                {"topic": "Scheme performance file", "fact": f"07_scheme_performance.csv is a single snapshot of {facts['nav_master_n_funds']} schemes without stated calculation windows; rank agreement with computed metrics is weak (Spearman {facts['reported_vs_computed']['spearman_cagr_3yr']:.2f} for 3-year CAGR, {facts['reported_vs_computed']['spearman_sharpe']:.2f} for Sharpe)."},
                {"topic": "Use of rankings", "fact": NOT_ADVICE},
                {"topic": "AUM snapshot count", "fact": f"{facts['aum_n_dates']} snapshot dates ({facts['aum_earliest_date']} to {facts['aum_latest_date']})."},
                {"topic": "Category-flow window", "fact": f"{facts['cat_n_months']} monthly observations ({facts['cat_min_month']} to {facts['cat_max_month']})."},
                {"topic": "Transaction date range", "fact": f"{facts['tx_min_date']} to {facts['tx_max_date']} across {facts['tx_count']:,} records."},
                {"topic": "Median |beta| and R-squared", "fact": f"Median |beta| is {facts['median_abs_beta']:.2f} and median R-squared is {facts['median_r2']:.2f}; fund NAVs behave unlike the benchmark indices."},
                {"topic": "NIFTY50 3-yr total change vs top-5 CAGR", "fact": f"In the supplied dataset, NIFTY50 3-yr total return is {facts['n50_3yr_total_pct']:.2f}% ({facts['n50_3yr_cagr_pct']:.2f}% CAGR) vs {facts['top5_cagr_mean']:.2f}% mean 3-yr CAGR for top-5 funds."},
                {"topic": "SIP median gap", "fact": f"Median inter-SIP gap is {facts['sip_median_gap']:.2f} days ({facts['at_risk_default_pct']:.2f}% flagged at >35 days) due to irregular transaction spacing."},
                {"topic": "Scheme-code mismatch", "fact": f"Scheme codes in 01_fund_master.csv ({facts['nav_master_n_funds']} schemes) differ from live AMFI codes in live_nav_all.csv ({facts['live_nav_meta']['n_funds']} funds)."},
                {"topic": "Constant risk-free rate", "fact": "Scorecard Sharpe, Sortino, and alpha assume a constant 6.5% annual risk-free rate; the recommender and rolling Sharpe chart use Rf = 0."},
                {"topic": "Unmapped benchmark funds", "fact": f"{len(facts['unmapped_funds'])} funds in 01_fund_master.csv have benchmarks not present in 10_benchmark_indices.csv."},
            ],
            "charts": {},
        },
        "conclusions": {
            "headline": headline_items,
            "next_steps": [
                "Integrate live AMFI NAV feeds and benchmark-aligned return series to validate beta and alpha.",
                "Capture scheduled SIP mandate dates to distinguish missed instalments from irregular transaction spacing.",
                "Address KYC pending rates across city tiers and expand B30 retail outreach.",
                "Extend benchmark mapping coverage for all scheme categories.",
                "Extend the existing Streamlit dashboard (dashboard/streamlit_app.py) with scheduled data refresh and hosted access.",
            ],
            "charts": {},
        },
        "slides": {
            "01_title": {"n_funds": facts["nav_n_funds"], "tx_count": facts["tx_count"], "n_tables": len(facts["schema_tables"])},
            "02_agenda": {"n_csvs": len(facts["dataset_rows"]), "n_funds": facts["nav_n_funds"], "n_tables": len(facts["schema_tables"])},
            "03_pipeline": {"raw_rows": facts["cleaning"]["total_raw_rows"], "cleaned_rows": facts["cleaning"]["total_cleaned_rows"], "nav_filled": facts["nav_filled_actual"], "n_tables": len(facts["schema_tables"])},
            "04_quality": {"raw_rows": facts["cleaning"]["total_raw_rows"], "nav_filled": facts["nav_filled_actual"], "failures": facts["cleaning"]["total_validation_failures"], "n_tables": len(facts["schema_tables"])},
            "05_trends": {"tracked_fund_houses": facts["aum_n_houses"], "tracked_schemes": facts["aum_latest_schemes"], "brief_industry_aum_lakh_crore_inr": BRIEF_INDUSTRY_AUM_LC, "brief_industry_schemes": BRIEF_INDUSTRY_SCHEMES, "sbi_aum_lakh_crore_inr": facts["sbi_latest_lc"], "total_aum_lakh_crore_inr": facts["total_aum_latest_lc"], "sbi_share_pct": facts["sbi_share_pct"], "sip_peak_crore_inr": facts["sip_peak_crore"], "sip_growth_pct": facts["sip_growth_pct"]},
            "06_flows": {"cat_n_months": facts["cat_n_months"], "top_cat": facts["cat_top_name"], "top_cat_crore_inr": facts["cat_top_crore"], "bottom_cat": facts["cat_bottom_name"], "bottom_cat_crore_inr": facts["cat_bottom_crore"], "equity_share_of_positive_inflows_pct": facts["eq_flow_share_of_pos_pct"]},
            "07_investors": {"tx_count": facts["tx_count"], "unique_investors": facts["tx_unique_investors"], "top_age_group": facts["top_age_group"], "top_age_pct": facts["top_age_pct"], "top_sip_state": facts["top_sip_state"], "top_sip_state_crore_inr": facts["top_sip_state_crore"], "kyc_pending_pct": facts["investor_extras"]["kyc_pending_pct_overall"]},
            "08_scorecard": {"top_fund": str(tf["scheme_name"]), "top_score": float(tf["score"]), "top_cagr_3yr_pct": float(tf["cagr_3yr_pct"]), "top_sharpe": float(tf["sharpe"])},
            "09_benchmarks": {"te_min_pct": facts["te_min"], "te_max_pct": facts["te_max"], "mapped_funds": facts["fvb_overall_n"], "beating_funds": facts["fvb_overall_beat"], "beating_pct": facts["fvb_overall_beat_pct"]},
            "10_risk": {"worst_var_fund": str(wf["scheme_name"]), "var_95_pct": float(wf["var_95_pct"]), "cvar_95_pct": float(wf["cvar_95_pct"]), "rolling_window_days": 90},
            "11_concentration": {"hhi_n_funds": facts["hhi_n_funds"], "most_conc_fund": str(mc["scheme_name"]), "most_conc_hhi": float(mc["hhi_sector"]), "least_conc_fund": str(lc["scheme_name"]), "least_conc_hhi": float(lc["hhi_sector"]), "top10_stocks_share_pct": facts["holdings_extras"]["top10_share_of_market_value_pct"]},
            "12_cohorts": {"n_sip_investors": facts["n_sip_investors"], "at_risk_pct": facts["at_risk_default_pct"], "median_gap_days": facts["sip_median_gap"], "cohort_2024_investors": int(facts["cohorts_year"].loc[facts["cohorts_year"]["cohort"] == "2024", "n_investors"].iloc[0])},
            "13_recommender": {"rf_rate_pct": 0, "low_top": str(facts["rec_tables"]["Low"].iloc[0]["scheme_name"]), "mod_top": str(facts["rec_tables"]["Moderate"].iloc[0]["scheme_name"]), "high_top": str(facts["rec_tables"]["High"].iloc[0]["scheme_name"])},
            "14_caveats": {"nav_years": facts["nav_years"], "median_abs_beta": facts["median_abs_beta"], "aum_snapshots": facts["aum_n_dates"], "cat_months": facts["cat_n_months"], "unmapped_funds": len(facts["unmapped_funds"])},
            "15_conclusions": {"folio_multiple": facts["folio_multiple"], "sip_peak_crore_inr": facts["sip_peak_crore"], "sbi_share_pct": facts["sbi_share_pct"]},
        },
    }

    written: list[Path] = []
    for key, data in payloads.items():
        path = out_dir / f"{key}.json"
        clean_data = _to_jsonable(data)
        path.write_text(json.dumps(clean_data, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(path)
    return written


def load_narrative(key: str) -> dict | list | None:
    """Load and validate asi/out/narr_<key>.md, returning None with a warning if missing/invalid."""
    path = ASI_OUT_DIR / f"narr_{key}.md"
    if not path.exists():
        logger.warning("Narrative file not found for %s: %s", key, path)
        return None
    try:
        text = path.read_text(encoding="utf-8")
        match = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        if not match:
            logger.warning("No fenced ```json block found in %s", path)
            return None
        parsed = json.loads(match.group(1))
    except Exception as exc:
        logger.warning("Failed to parse narrative JSON in %s: %s", path, exc)
        return None

    if key == "slides":
        if not isinstance(parsed, list) or len(parsed) != 15:
            logger.warning("Invalid slides narrative in %s: expected 15-item list", path)
            return None
        for idx, item in enumerate(parsed):
            if not isinstance(item, dict) or not all(k in item for k in ("title", "bullets", "notes")):
                logger.warning("Invalid slide item %d in %s", idx, path)
                return None
    else:
        required = ("heading", "paragraphs", "bullets", "callout", "chart_captions")
        if not isinstance(parsed, dict) or not all(k in parsed for k in required):
            logger.warning("Invalid narrative keys in %s: expected %s", path, required)
            return None
        if not isinstance(parsed["paragraphs"], list) or not isinstance(parsed["bullets"], list) or not isinstance(parsed["chart_captions"], dict):
            logger.warning("Invalid narrative field types in %s", path)
            return None

    return parsed


def _add_narrative_section(
    story: list,
    section_num: int,
    key: str,
    fallback_heading: str,
    fallback_paragraphs: list[str],
    fallback_bullets: list[str],
    fallback_callout: str | None,
    styles: dict,
    callout_color=TEAL_RL,
    first_flowable=None,
    keep_bullets: bool = False,
    keep_paragraphs: slice = slice(None),
    use_narrative: bool = True,
) -> dict[str, str]:
    """Render a PDF section from ASI narrative JSON (or fallback text) without orphaned headings."""
    narr = load_narrative(key) if use_narrative else None
    if narr is not None:
        heading = f"{section_num}. {prettify_numbers(str(narr['heading']))}"
        # Narrative bullets mostly restate the paragraphs and tables, so they are off by default.
        paragraphs = [
            prettify_numbers(str(p).replace(" The monthly transaction trend (chart 15_monthly_tx_trend) situates this activity over time.", ""))
            for p in narr["paragraphs"][keep_paragraphs]
        ]
        bullets = [prettify_numbers(str(b)) for b in narr["bullets"]] if keep_bullets else []
        callout = prettify_numbers(str(narr["callout"])) if narr.get("callout") else None
        captions = {str(k): prettify_numbers(str(v)) for k, v in narr.get("chart_captions", {}).items()}
    else:
        heading = f"{section_num}. {prettify_numbers(fallback_heading)}"
        paragraphs = [prettify_numbers(str(p)) for p in fallback_paragraphs]
        bullets = [prettify_numbers(str(b)) for b in fallback_bullets]
        callout = prettify_numbers(str(fallback_callout)) if fallback_callout else None
        captions = {}

    flowables = [Paragraph(pdf_safe(p), styles["body"]) for p in paragraphs]
    flowables.extend(_bullet(b, styles) for b in bullets)
    if callout:
        flowables.append(Spacer(1, 0.12 * cm))
        flowables.append(_rl_callout(callout, styles, callout_color))
        flowables.append(Spacer(1, 0.18 * cm))

    if flowables:
        story.append(_rl_section(heading, flowables[0], styles, level="h1"))
        story.extend(flowables[1:])
    elif first_flowable is not None:
        story.append(_rl_section(heading, first_flowable, styles, level="h1"))
    else:
        story.append(Paragraph(pdf_safe(heading), styles["h1"]))

    return captions


AI_TOOLS_STATEMENT = (
    "AI language-model tools generated parts of the code in this project, including the dashboa"
    "rd app, Monte Carlo simulation, efficient frontier, email report, scheduler, tests and rep"
    "ort narrative (prompts and outputs are in the nebius/ and asi/ folders). AI tools were als"
    "o used for the later fixes, the Power BI dashboard generator and export, report and slide "
    "editing, and review. The narrative text was generated from computed facts and then edited "
    "with AI assistance."
)

CHART_H = 7.0 * cm


def build_pdf(facts: dict, out_path: Path) -> None:
    """Build reports/Final_Report.pdf using ReportLab Platypus."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _rl_styles()

    def draw_later_pages(canvas, doc) -> None:
        canvas.saveState()
        w, h = A4
        canvas.setStrokeColor(BORDER_RL)
        canvas.setLineWidth(0.5)
        canvas.line(1.8 * cm, h - 1.4 * cm, w - 1.8 * cm, h - 1.4 * cm)
        canvas.line(1.8 * cm, 1.5 * cm, w - 1.8 * cm, 1.5 * cm)
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED_RL)
        canvas.drawString(1.8 * cm, 1.05 * cm, "Bluestock Mutual Fund Analytics | Final Report")
        canvas.drawRightString(w - 1.8 * cm, 1.05 * cm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.9 * cm,
        bottomMargin=1.9 * cm,
        title="Bluestock Mutual Fund Analytics - Final Report",
    )

    story = []

    # Title Page
    story.append(Spacer(1, 3.0 * cm))
    story.append(_rl_callout("PROJECT DELIVERABLE", styles, TEAL_RL))
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Bluestock Mutual Fund Analytics - Final Report", styles["title"]))
    story.append(Paragraph("Data ingestion, performance analytics and investor insights", styles["subtitle"]))
    story.append(Spacer(1, 1.0 * cm))
    meta_rows = [
        ["Team Members", ", ".join(facts["team"])],
        ["Report Date", facts["today_str"]],
        ["Universe Covered", f"{facts['nav_n_funds']} mutual fund schemes ({facts['nav_min_date']} to {facts['nav_max_date']})"],
        ["Data Warehouse", f"SQLite star schema ({len(facts['schema_tables'])} tables)"],
    ]
    story.append(_rl_table(["Project Metadata", "Details"], meta_rows, None, set(), styles))
    story.append(Spacer(1, 2.2 * cm))
    story.append(
        Paragraph(
            "All figures are computed from the 10 provided CSV files unless listed in Section 2 (Data Sources, Provenance and External Assumptions). " + AUTHENTICITY_PLAIN,
            styles["footnote"],
        )
    )
    story.append(PageBreak())

    # Table of Contents
    toc_items = [
        "1. Executive Summary",
        "2. Data Sources, Provenance and External Assumptions",
        "3. Data Quality and Cleaning",
        "4. Market and Industry Trends",
        "5. Category Flows and Portfolio Composition",
        "6. Investor Demographics and Geography",
        "7. Fund Performance and Scorecard Analysis",
        "8. Benchmark Comparison and Tracking Error",
        "9. Risk Analysis",
        "10. Investor Behaviour and SIP Continuity",
        "11. Fund Recommender",
        "12. Dashboard",
        "13. Limitations and Caveats",
        "14. Conclusions and Recommended Next Steps",
        "15. Appendix: Database Tables and Deliverables",
        "16. Use of AI Tools",
    ]
    story.append(_rl_section("Table of Contents", Paragraph(toc_items[0], styles["body"]), styles, level="h1"))
    for item in toc_items[1:]:
        story.append(Paragraph(item, styles["body"]))
    story.append(Spacer(1, 0.3 * cm))

    # 1. Executive Summary
    tf = facts["top_fund"]
    wf = facts["worst_var_fund"]
    _add_narrative_section(
        story,
        1,
        "exec_summary",
        "Executive Summary",
        [],
        [
            f"<b>Top-ranked fund:</b> {_short_scheme(tf['scheme_name'], 50)} leads the {facts['nav_n_funds']}-fund scorecard (score {tf['score']:.2f}/100) with a 3-yr CAGR of {tf['cagr_3yr_pct']:.2f}% and Sharpe ratio of {tf['sharpe']:.2f}.",
            f"<b>Tracked fund-house concentration:</b> Across {facts['aum_n_dates']} AUM snapshots, SBI Mutual Fund holds {facts['sbi_latest_lc']:.2f} lakh crore INR ({facts['sbi_share_pct']:.1f}% of the {facts['total_aum_latest_lc']:.2f} lakh crore INR total of {facts['aum_n_houses']} tracked fund houses on {facts['aum_latest_date']}).",
            f"<b>SIP momentum:</b> Monthly SIP inflows reached a record {facts['sip_peak_crore']:,.0f} crore INR in {facts['sip_peak_month']}, up {facts['sip_growth_pct']:.1f}% from {facts['sip_first_crore']:,.0f} crore INR in {facts['sip_first_month']}.",
            f"<b>Folio expansion:</b> Total industry folios grew {facts['folio_multiple']:.2f}x from {facts['folio_first_crore']:.2f} crore ({facts['folio_first_month']}) to {facts['folio_last_crore']:.2f} crore ({facts['folio_last_month']}), with equity at {facts['equity_folio_share_pct']:.1f}%.",
            f"<b>Tail risk:</b> {_short_scheme(wf['scheme_name'], 48)} carries the steepest daily tail loss (95% VaR {wf['var_95_pct']:.2f}%, 95% CVaR {wf['cvar_95_pct']:.2f}%, worst day {wf['worst_day_pct']:.2f}%).",
            f"<b>SIP continuity caveat:</b> {facts['at_risk_default']:,} of {facts['n_sip_investors']:,} SIP investors ({facts['at_risk_default_pct']:.1f}%) are flagged at risk at the 35-day gap threshold, reflecting irregular transaction spacing (median gap {facts['sip_median_gap']:.1f} days).",
        ],
        None,
        styles,
    )

    # 2. Data Sources, Provenance and External Assumptions
    _add_narrative_section(
        story,
        2,
        "data_sources",
        "Data Sources, Provenance and External Assumptions",
        [
            f"Every analytical figure in this report is computed from the 10 provided CSV datasets, loaded into an {len(facts['schema_tables'])}-table SQLite star schema "
            f"(2 dimension tables and {len(facts['schema_tables']) - 2} fact tables).",
            "The ETL pipeline (scripts/etl_pipeline.py) checks the raw files, cleans and validates them, loads the SQLite database and computes the performance metrics. "
            "A live api.mfapi.in NAV pull is used only to validate the feed and scheme renames.",
        ],
        [],
        None,
        styles,
        use_narrative=False,
    )
    story.append(
        _rl_callout(
            f"<b>Data authenticity.</b> The project brief (Note on Data Authenticity, p. 21) states: \"{AUTHENTICITY_QUOTE}\"",
            styles,
            RED_RL,
        )
    )
    story.append(Spacer(1, 0.18 * cm))
    ds_rows = [
        [
            r["file"],
            f"{r['rows']:,}",
            f"{r['cols']}",
            r["period"] + (
                f"; {facts['nav_orig_actual']:,} raw + {facts['nav_filled_actual']:,} forward-filled"
                if r["file"] == "02_nav_history.csv" else ""
            ),
        ]
        for r in facts["dataset_rows"]
    ]
    story.append(
        KeepTogether([
            _rl_table(["Processed File", "Cleaned Rows", "Cols", "Period / Scope"], ds_rows, [4.8 * cm, 2.2 * cm, 1.2 * cm, 9.0 * cm], {1, 2}, styles),
            Spacer(1, 0.25 * cm),
        ])
    )
    ext_rows = []
    for ext in _external_inputs_list(facts):
        val = ext["value"]
        if isinstance(val, dict):
            if "n_funds" in val:
                val_str = f"{val['n_funds']} funds, {val['total_rows']:,} rows (scheme renames verified)"
            elif "unmapped_count" in val:
                val_str = f"7 index pairs; {val['unmapped_count']} unmapped ({val['unmapped_funds']})"
            else:
                val_str = str(val)
        else:
            val_str = str(val)
        ext_rows.append([ext["item"], val_str, ext["why"]])
    story.append(
        _rl_table(
            ["External Input / Assumption", "Value", "Usage / Provenance"],
            ext_rows,
            [4.2 * cm, 7.6 * cm, 5.4 * cm],
            set(),
            styles,
        )
    )
    # 3. Data Quality and Cleaning
    cl = facts["cleaning"]
    _add_narrative_section(
        story,
        3,
        "data_quality",
        "Data Quality and Cleaning",
        [
            f"Across all 10 source files, {cl['total_raw_rows']:,} raw rows were validated and {cl['total_cleaned_rows']:,} cleaned rows were produced. "
            f"Automated checks recorded {cl['total_validation_failures']} dropped/flagged anomalies. "
            f"The only structural expansion was calendar forward-filling of NAVs ({facts['nav_orig_actual']:,} original + {facts['nav_filled_actual']:,} forward-filled = {facts['nav_total_actual']:,} rows); "
            f"the only nulls remaining are the expected 12 initial months of yoy_growth_pct in 04_monthly_sip_inflows.csv."
        ],
        [],
        None,
        styles,
    )
    cl_rows = [
        [e["file"], f"{e['raw_rows']:,}", f"{e['cleaned_rows']:,}", e["nulls_before"], e["nulls_after"]]
        for e in cl["entries"]
    ]
    story.append(_rl_table(["Dataset", "Raw Rows", "Cleaned Rows", "Nulls Before", "Nulls After"], cl_rows, None, {1, 2}, styles))

    # 4. Market and Industry Trends
    mt_caps = _add_narrative_section(
        story,
        4,
        "market_trends",
        "Market and Industry Trends",
        [
            f"AUM of the {facts['aum_n_houses']} tracked fund houses rose from {facts['total_aum_earliest_lc']:.2f} lakh crore INR ({facts['aum_earliest_date']}) to {facts['total_aum_latest_lc']:.2f} lakh crore INR ({facts['aum_latest_date']}), "
            f"with SBI Mutual Fund leading at {facts['sbi_latest_lc']:.2f} lakh crore INR ({facts['sbi_share_pct']:.1f}%). "
            f"Monthly SIP inflows peaked at {facts['sip_peak_crore']:,.0f} crore INR in {facts['sip_peak_month']}, while industry folios expanded {facts['folio_multiple']:.2f}x."
        ],
        [],
        None,
        styles,
    )
    mt_chart_fallbacks = [
        ("01_nav_trend", f"NAV history spans {facts['nav_n_funds']} schemes from {facts['nav_min_date']} to {facts['nav_max_date']} ({facts['nav_years']:.2f} years)."),
        ("02_aum_grouped_bar", f"AUM across {facts['aum_n_houses']} tracked fund houses expanded from {facts['total_aum_earliest_lc']:.2f} lakh crore INR ({facts['aum_earliest_date']}) to {facts['total_aum_latest_lc']:.2f} lakh crore INR ({facts['aum_latest_date']})."),
        ("03_sip_inflow_trend", f"Monthly SIP inflows peaked at {facts['sip_peak_crore']:,.0f} crore INR ({facts['sip_peak_month']}); active SIP accounts reached {facts['sip_last_accounts_crore']:.2f} crore."),
        ("10_folio_growth", f"Industry folios grew {facts['folio_multiple']:.2f}x to {facts['folio_last_crore']:.2f} crore, led by equity folios ({facts['equity_folio_share_pct']:.1f}%)."),
    ]
    for ckey, fcap in mt_chart_fallbacks:
        story.append(KeepTogether([_rl_image(facts["charts"][ckey], max_h=CHART_H), Paragraph(pdf_safe(mt_caps.get(ckey, fcap)), styles["caption"])]))

    # 5. Category Flows and Portfolio Composition
    fc_caps = _add_narrative_section(
        story,
        5,
        "flows_composition",
        "Category Flows and Portfolio Composition",
        [
            f"Category net inflows span {facts['cat_n_months']} months ({facts['cat_min_month']} to {facts['cat_max_month']}), led by {facts['cat_top_name']} ({facts['cat_top_crore']:,.0f} crore INR). "
            f"Portfolio holdings cover {facts['hold_rows']} positions across {facts['hold_stocks']} distinct stocks and {facts['hold_sectors']} sectors, with the top 10 stocks accounting for {facts['holdings_extras']['top10_share_of_market_value_pct']:.2f}% of market value."
        ],
        [],
        None,
        styles,
    )
    for ckey, fcap in [
        ("04_category_inflow_heatmap", f"Category net inflows cover {facts['cat_n_months']} months ({facts['cat_min_month']} to {facts['cat_max_month']})."),
        ("12_sector_allocation_donut", f"Portfolio holdings ({facts['hold_rows']} rows across {facts['hold_stocks']} stocks and {facts['hold_sectors']} sectors) are led by {facts['hold_top_sector']}."),
    ]:
        story.append(KeepTogether([_rl_image(facts["charts"][ckey], max_h=CHART_H), Paragraph(pdf_safe(fc_caps.get(ckey, fcap)), styles["caption"])]))

    top10_stk_rows = [
        [r["stock_symbol"], r["stock_name"], f"{r['total_market_value_cr']:,.2f}", f"{int(r['n_funds'])}"]
        for r in facts["holdings_extras"]["top10_stocks"]
    ]
    story.append(
        KeepTogether([
            Paragraph("Top 10 Portfolio Stocks by Market Value", styles["h2"]),
            _rl_table(["Symbol", "Stock Name", "Mkt Value (Cr)", "Funds"], top10_stk_rows, None, {2, 3}, styles),
            Spacer(1, 0.2 * cm),
        ])
    )

    # 6. Investor Demographics and Geography
    ig_caps = _add_narrative_section(
        story,
        6,
        "investors_geo",
        "Investor Demographics and Geography",
        [
            f"Transaction records cover {facts['tx_count']:,} transactions from {facts['tx_unique_investors']:,} unique investors totaling {facts['tx_total_crore']:,.1f} crore INR "
            f"({facts['tx_min_date']} to {facts['tx_max_date']}). Mix: {facts['tx_sip_pct']:.1f}% SIP, {facts['tx_lumpsum_pct']:.1f}% Lumpsum, {facts['tx_redemption_pct']:.1f}% Redemption; "
            f"KYC verified rate is {facts['kyc_verified_pct']:.1f}% and {facts['top_payment_mode']} is the top payment mode ({facts['top_payment_pct']:.1f}%)."
        ],
        [],
        None,
        styles,
    )
    for ckey, fcap in [
        ("05_age_group_pie", f"Age distribution: {facts['top_age_group']} is the largest cohort ({facts['top_age_pct']:.1f}% of transactions)."),
        ("08_sip_by_state", f"Geographic SIP concentration: {facts['top_sip_state']} leads with {facts['top_sip_state_crore']:.2f} crore INR."),
        ("14_tx_type_mix", "Transaction type share across SIP, Lumpsum, and Redemption."),
    ]:
        story.append(KeepTogether([_rl_image(facts["charts"][ckey], max_h=CHART_H), Paragraph(pdf_safe(ig_caps.get(ckey, fcap)), styles["caption"])]))

    # 7. Fund Performance and Scorecard Analysis
    perf_caps = _add_narrative_section(
        story,
        7,
        "performance",
        "Fund Performance and Scorecard Analysis",
        [
            "Funds are ranked using a percentile composite score with weights: 30% 3-yr CAGR, 25% Sharpe ratio, 20% annual alpha, 15% inverse expense ratio, and 10% inverse max drawdown (Rf = 6.5%)."
        ],
        [],
        None,
        styles,
    )
    sc_rows = [
        [
            f"{int(r['rank'])}",
            _short_scheme(r["scheme_name"], 32),
            str(r["category"]),
            f"{r['cagr_3yr_pct']:.2f}",
            f"{r['sharpe']:.2f}",
            f"{r['alpha_annual_pct']:.2f}",
            f"{r['expense_ratio_pct']:.2f}",
            f"{r['max_drawdown_pct']:.2f}",
            f"{r['score']:.2f}",
        ]
        for _, r in facts["top10_scorecard"].iterrows()
    ]
    story.append(
        KeepTogether([
            _rl_table(["#", "Scheme", "Cat.", "3Y CAGR %", "Sharpe", "Alpha %", "Exp %", "Max DD %", "Score"], sc_rows, None, {0, 3, 4, 5, 6, 7, 8}, styles),
            Spacer(1, 0.25 * cm),
        ])
    )
    story.append(_rl_callout(NOT_ADVICE, styles, RED_RL))
    # 8. Benchmark Comparison and Tracking Error
    bm_caps = _add_narrative_section(
        story,
        8,
        "benchmarks",
        "Benchmark Comparison and Tracking Error",
        [
            f"Across {facts['fvb_overall_n']} funds mapped to the 7 benchmark indices in 10_benchmark_indices.csv, {facts['fvb_overall_beat']} ({facts['fvb_overall_beat_pct']:.1f}%) beat their mapped benchmark's 3-year CAGR in the supplied dataset "
            f"({len(facts['unmapped_funds'])} funds remain unmapped). Annualized tracking error ranges from {facts['te_min']:.2f}% to {facts['te_max']:.2f}%."
        ],
        [],
        None,
        styles,
        keep_paragraphs=slice(1, None),
    )
    idx_rows = [
        [
            str(r["index_name"]),
            f"{int(r['n_days']):,}",
            f"{r['total_return_3yr_pct']:.2f}",
            f"{r['cagr_3yr_pct']:.2f}",
            f"{r['ann_volatility_pct']:.2f}",
            f"{r['max_drawdown_pct']:.2f}",
        ]
        for _, r in facts["index_stats"].iterrows()
    ]
    story.append(
        KeepTogether([
            Paragraph("Benchmark Index Performance in the Supplied Dataset (7 Indices)", styles["h2"]),
            _rl_table(["Index", "Days", "3Y Ret %", "3Y CAGR %", "Ann Vol %", "Max DD %"], idx_rows, None, {1, 2, 3, 4, 5}, styles),
            Spacer(1, 0.25 * cm),
        ])
    )
    fvb_rows = [
        [str(r["index_name"]), f"{int(r['n_funds'])}", f"{int(r['n_beating'])}", f"{r['beat_share_pct']:.2f}%"]
        for _, r in facts["fvb_by_benchmark"].iterrows()
    ]
    story.append(
        KeepTogether([
            Paragraph("Fund vs. Own Mapped Benchmark (3-Year CAGR Beat Rate)", styles["h2"]),
            _rl_table(["Mapped Benchmark", "Funds", "Beating", "Beat Share %"], fvb_rows, None, {1, 2, 3}, styles),
            Spacer(1, 0.25 * cm),
        ])
    )
    story.append(
        KeepTogether([
            _rl_image(facts["charts"]["benchmark_comparison"], max_h=CHART_H),
            Paragraph(
                pdf_safe(bm_caps.get("benchmark_comparison", f"Benchmark comparison vs NIFTY50 and NIFTY100; annualized tracking error ranges from {facts['te_min']:.2f}% to {facts['te_max']:.2f}%.")),
                styles["caption"],
            ),
        ])
    )
    te_wide = facts["tracking_err"].pivot(index="fund", columns="benchmark", values="tracking_error_pct")
    te_wide = te_wide.loc[facts["tracking_err"]["fund"].drop_duplicates()]
    te_rows = [
        [_short_scheme(fund, 45), f"{r['NIFTY50']:.2f}", f"{r['NIFTY100']:.2f}"]
        for fund, r in te_wide.iterrows()
    ]
    story.append(
        KeepTogether([
            Paragraph("Tracking Error of the Top-5 Funds (3 Years, %)", styles["h2"]),
            _rl_table(["Top-5 Fund", "vs NIFTY50", "vs NIFTY100"], te_rows, None, {1, 2}, styles),
        ])
    )

    # 9. Risk Analysis
    risk_caps = _add_narrative_section(
        story,
        9,
        "risk",
        "Risk Analysis",
        [],
        [],
        None,
        styles,
    )
    var_rows = [
        [
            f"{int(r['var_rank'])}",
            _short_scheme(r["scheme_name"], 40),
            str(r["category"]),
            f"{r['var_95_pct']:.2f}",
            f"{r['cvar_95_pct']:.2f}",
            f"{r['var_99_pct']:.2f}",
            f"{r['worst_day_pct']:.2f}",
        ]
        for _, r in facts["top10_var"].iterrows()
    ]
    story.append(
        KeepTogether([
            _rl_table(["#", "Scheme", "Cat.", "VaR 95%", "CVaR 95%", "VaR 99%", "Worst Day %"], var_rows, None, {0, 3, 4, 5, 6}, styles),
            Spacer(1, 0.25 * cm),
        ])
    )
    story.append(
        KeepTogether([
            _rl_image(facts["charts"]["rolling_sharpe"], max_h=CHART_H),
            Paragraph(pdf_safe(risk_caps.get("rolling_sharpe", "Rolling 90-day Sharpe ratio across top-ranked schemes.")), styles["caption"]),
        ])
    )
    mc = facts["most_conc"]
    lc = facts["least_conc"]
    band_str = ", ".join(f"{k}: {v}" for k, v in facts["hhi_bands"].items())
    story.append(
        Paragraph(
            pdf_safe(
                f"<b>Sector Concentration (HHI across {facts['hhi_n_funds']} schemes):</b> Band distribution is {band_str}. "
                f"Most concentrated: {_short_scheme(mc['scheme_name'], 42)} (HHI {mc['hhi_sector']:,.1f}, top sector {mc['top_sector']} at {mc['top_sector_weight']:.1f}%). "
                f"Least concentrated: {_short_scheme(lc['scheme_name'], 42)} (HHI {lc['hhi_sector']:,.1f}, top sector {lc['top_sector']} at {lc['top_sector_weight']:.1f}%)."
            ),
            styles["body"],
        )
    )

    # 10. Investor Behaviour and SIP Continuity
    _add_narrative_section(
        story,
        10,
        "behaviour",
        "Investor Behaviour and SIP Continuity",
        [],
        [],
        None,
        styles,
    )
    coh_rows = [
        [str(r["cohort"]), f"{int(r['n_investors']):,}", f"{r['avg_sip_inr']:,.2f}", f"{r['total_invested_cr']:,.2f}", _short_scheme(r["top_fund_preference"], 26), f"{r['top_fund_share_pct']:.2f}%"]
        for _, r in _cohort_rows(facts).iterrows()
    ]
    story.append(
        _rl_table(
            ["Cohort", "Investors", "Avg SIP (INR)", "Invested (Cr)", "Top Fund", "Top Share"],
            coh_rows,
            None,
            {1, 2, 3, 5},
            styles,
        )
    )
    story.append(Spacer(1, 0.25 * cm))
    sens_rows = [
        [f"> {r['threshold_days']} days", f"{r['at_risk_count']:,}", f"{r['at_risk_pct']:.1f}%"]
        for r in facts["sip_sensitivity"]
    ]
    story.append(
        KeepTogether([
            _rl_table(["Gap Threshold", "Investors Flagged", "Share of SIP Investors (%)"], sens_rows, None, {1, 2}, styles),
            Spacer(1, 0.2 * cm),
        ])
    )
    if load_narrative("behaviour") is None:
        story.append(_rl_callout(
            f"<b>SIP Continuity Caveat:</b> Out of {facts['n_sip_investors']:,} SIP investors, {facts['at_risk_default']:,} ({facts['at_risk_default_pct']:.1f}%) exceed the 35-day gap threshold. "
            f"Because transaction dates exhibit irregular transaction spacing (median gap {facts['sip_median_gap']:.1f} days), this metric is highly sensitive to the chosen threshold.",
            styles,
            RED_RL,
        ))

    # 11. Fund Recommender
    _add_narrative_section(
        story,
        11,
        "recommender",
        "Fund Recommender",
        [
            "scripts/recommender.py maps 3 user risk appetites onto 5 dataset risk_grade values: Low -> [Low], Moderate -> [Moderate, Moderately High], High -> [High, Very High], ranking eligible funds by Sharpe ratio (Rf = 0).",
            "These Sharpe values differ from the scorecard's, which uses a 6.5% risk-free rate. Liquid-fund Sharpe ratios are very high because daily volatility is close to zero. "
            "Maximum drawdowns in these tables are the reported figures from 07_scheme_performance.csv.",
        ],
        [],
        None,
        styles,
        use_narrative=False,
    )
    story.append(_rl_callout(NOT_ADVICE, styles, RED_RL))
    story.append(Spacer(1, 0.18 * cm))
    for level in ["Low", "Moderate", "High"]:
        df_rec = facts["rec_tables"][level]
        r_rows = [
            [
                f"{int(r['pick'])}",
                _short_scheme(r["scheme_name"], 38),
                str(r["risk_grade"]),
                f"{r['sharpe']:.2f}",
                f"{r['cagr_3yr_pct']:.2f}",
                f"{r['expense_ratio_pct']:.2f}",
                f"{r['max_drawdown_pct']:.2f}",
            ]
            for _, r in df_rec.iterrows()
        ]
        story.append(
            KeepTogether([
                Paragraph(f"Top 3 Recommendations: {level} Risk Appetite", styles["h2"]),
                _rl_table(["#", "Scheme", "Risk Grade", "Sharpe", "3Y CAGR %", "Exp %", "Max DD %"], r_rows, None, {0, 3, 4, 5, 6}, styles),
            ])
        )

    # 12. Dashboard
    story.append(PageBreak())
    story.append(
        _rl_section(
            "12. Dashboard",
            Paragraph(
                "The Power BI dashboard (dashboard/bluestock_mf_dashboard.pbix, exported to dashboard/Dashboard.pdf) has four report pages "
                "with slicers, plus a NAV Detail drill-through from the fund scorecard.",
                styles["body"],
            ),
            styles,
        )
    )
    for fname, page, caption in DASHBOARD_PAGES:
        story.append(
            KeepTogether([
                _rl_image(require_file(DASHBOARD_DIR / fname), max_w=17.0 * cm, max_h=10.4 * cm),
                Paragraph(pdf_safe(f"{page}: {caption}"), styles["caption"]),
            ])
        )

    # 13. Limitations and Caveats
    _add_narrative_section(
        story,
        13,
        "limitations",
        "Limitations and Caveats",
        [],
        [
            f"<b>Data authenticity:</b> {AUTHENTICITY_PLAIN}",
            f"<b>5-year CAGR unavailable:</b> NAV history covers {facts['nav_years']:.2f} years ({facts['nav_min_date']} to {facts['nav_max_date']}), so 5-year rolling/trailing CAGR cannot be computed from NAVs.",
            f"<b>Fund NAVs vs. benchmark indices:</b> NAV series behave unlike the benchmark indices: median |beta| in alpha_beta.csv is {facts['median_abs_beta']:.4f} (median R-squared {facts['median_r2']:.6f}). Over the last 3 years in the supplied dataset NIFTY50 returned {facts['n50_3yr_cagr_pct']:.2f}% CAGR ({facts['n50_3yr_total_pct']:.1f}% total) vs. {facts['top5_cagr_mean']:.2f}% average 3-yr CAGR for the top-5 funds.",
            f"<b>Short observation windows:</b> AUM spans {facts['aum_n_dates']} snapshots, category inflows cover {facts['cat_n_months']} months, and investor transactions span {facts['tx_min_date']} to {facts['tx_max_date']} with irregular transaction spacing.",
            f"<b>Scheme-code differences & constant Rf:</b> Scheme codes in 01_fund_master.csv differ from live AMFI codes; {len(facts['unmapped_funds'])} funds lack a matching index in 10_benchmark_indices.csv; scorecard Sharpe, Sortino, and alpha assume a constant Rf = 6.5% (recommender and rolling Sharpe use Rf = 0).",
        ],
        None,
        styles,
        keep_bullets=True,
    )

    story.append(
        _rl_callout(
            f"<b>Data authenticity (project brief, p. 21):</b> \"{AUTHENTICITY_QUOTE}\" Findings based on NAVs or transactions describe this dataset, not live markets or real investors. {NOT_ADVICE}",
            styles,
            RED_RL,
        )
    )

    # 14. Conclusions and Recommended Next Steps
    _add_narrative_section(
        story,
        14,
        "conclusions",
        "Conclusions and Recommended Next Steps",
        [],
        [
            f"SBI MF holds {facts['sbi_share_pct']:.1f}% of AUM across the {facts['aum_n_houses']} tracked fund houses, while retail participation is broadening ({facts['folio_multiple']:.2f}x folio growth, record {facts['sip_peak_crore']:,.0f} crore INR monthly SIP).",
            "In this dataset, risk-adjusted scoring separates large/mid-cap schemes from small-cap schemes that dominate tail-risk (VaR/CVaR) rankings. " + NOT_ADVICE,
            "<b>Next Step 1:</b> Integrate live AMFI NAV feeds and benchmark-aligned return series to validate beta and alpha.",
            "<b>Next Step 2:</b> Capture scheduled SIP mandate dates to measure genuine investor churn.",
            "<b>Next Step 3:</b> Publish the Power BI dashboard (dashboard/bluestock_mf_dashboard.pbix) to Power BI Service with scheduled refresh, and host the Streamlit app (dashboard/streamlit_app.py).",
        ],
        None,
        styles,
        keep_bullets=True,
        keep_paragraphs=slice(2, 3),
    )

    # 15. Appendix
    if facts["db_exists"]:
        tables = "SQLite tables in bluestock_mf.db (rows): " + ", ".join(
            f"{r['table']} ({r['rows']:,})" for r in facts["db_counts"]
        ) + "."
    else:
        tables = "SQLite database data/db/bluestock_mf.db was not present at build time; table counts skipped."
    story.append(_rl_section("15. Appendix: Database Tables and Deliverables", Paragraph(tables, styles["body"]), styles, level="h1"))
    story.append(
        Paragraph(
            "<b>Deliverables:</b> reports/Final_Report.pdf, reports/Presentation.pptx, dashboard/bluestock_mf_dashboard.pbix, dashboard/Dashboard.pdf, data/db/bluestock_mf.db, scripts/recommender.py, and processed analytics CSVs/charts.",
            styles["body"],
        )
    )

    story.append(_rl_section("16. Use of AI Tools", Paragraph(pdf_safe(AI_TOOLS_STATEMENT), styles["body"]), styles, level="h1"))

    doc.build(story, onLaterPages=draw_later_pages)


def build_pptx(facts: dict, out_path: Path) -> None:
    """Build reports/Presentation.pptx (16:9 widescreen, the brief's 12-slide order)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    sw = prs.slide_width

    slides_narr = load_narrative("slides")

    def _slide_copy(idx: int, def_title: str, def_bullets: list[str], def_notes: str) -> tuple[str, list[str], str]:
        if slides_narr is not None and 0 <= idx < len(slides_narr):
            item = slides_narr[idx]
            return (
                prettify_numbers(str(item["title"])),
                [prettify_numbers(str(b)) for b in item["bullets"]],
                prettify_numbers(str(item["notes"])),
            )
        return def_title, def_bullets, def_notes

    # 1. Title slide
    s1 = prs.slides.add_slide(blank)
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), sw, Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY_PPT
    bg.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.0), Inches(0.14), Inches(3.2))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL_PPT
    accent.line.fill.background()

    asi_sub = (
        prettify_numbers(str(slides_narr[0]["title"]))
        if slides_narr is not None and len(slides_narr) > 0 and slides_narr[0].get("title")
        else "Data ingestion, performance analytics and investor insights"
    )
    _, _, n1 = _slide_copy(
        0,
        "Bluestock Mutual Fund Analytics",
        [],
        f"Welcome to the Bluestock Mutual Fund Analytics presentation dated {facts['today_str']}. We analyze {facts['nav_n_funds']} mutual funds, {facts['tx_count']:,} investor transactions, and industry AUM/SIP trends.",
    )
    t1 = "Bluestock Mutual Fund Analytics"
    tb = s1.shapes.add_textbox(Inches(1.2), Inches(1.95), Inches(11.2), Inches(3.4))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = t1
    p0.font.name = "Calibri"
    p0.font.size = Pt(36)
    p0.font.bold = True
    p0.font.color.rgb = WHITE_PPT
    p1 = tf.add_paragraph()
    p1.text = asi_sub
    p1.font.name = "Calibri"
    p1.font.size = Pt(22 if len(asi_sub) <= 55 else 20)
    p1.font.color.rgb = TEAL_PPT
    p1.space_before = Pt(12)
    p2 = tf.add_paragraph()
    p2.text = f"Team: {', '.join(facts['team'])}   |   {facts['today_str']}"
    p2.font.name = "Calibri"
    p2.font.size = Pt(16)
    p2.font.color.rgb = LIGHT_BG_PPT
    p2.space_before = Pt(28)
    _set_notes(s1, n1)

    # 2. Problem & Objective
    s2 = prs.slides.add_slide(blank)
    _add_slide_header(s2, "Problem & Objective", sw)
    _add_bullets(
        s2,
        [
            "Problem: investors and advisors struggle to pick funds with data, because data is fragmented.",
            "Unified analytics platforms are lacking and the risk and return metrics are complex.",
            "Objective: bring 10 datasets into one cleaned SQLite warehouse.",
            f"Objective: compare {facts['nav_n_funds']} schemes on return, risk, cost and benchmark behaviour.",
            "Objective: analyse investor transaction patterns and SIP continuity.",
            "Objective: present the results in a dashboard, a report and a fund recommender.",
        ],
        0.7, 1.6, 11.9, 5.2, font_size=20, max_chars=200,
    )
    _set_notes(s2, "The problem statement follows the project brief; the objectives are what this project delivers.")

    # 3. Data sources, assumptions and authenticity
    sd = prs.slides.add_slide(blank)
    _add_slide_header(sd, "Data Sources and Authenticity", sw)
    live = facts["live_nav_meta"]
    sd_bottom = _add_ppt_table(
        sd,
        ["Source / Assumption", "Detail"],
        [
            ["Provided data", f"{len(facts['dataset_rows'])} CSV files, {facts['cleaning']['total_raw_rows']:,} raw rows"],
            ["NAV history", f"{facts['nav_orig_actual']:,} raw rows + {facts['nav_filled_actual']:,} forward-filled; metrics use trading days"],
            ["Live feed (validation only)", f"api.mfapi.in, {live['n_funds']} funds, {live['total_rows']:,} rows; not used in analytics"],
            ["Risk-free rate", "6.5% for scorecard Sharpe, Sortino, alpha; 0 for recommender and rolling Sharpe"],
            ["Annualisation", "252 trading days a year"],
            ["City tiers", "T30 = top 30 cities by mutual fund AUM; B30 = all others"],
            ["Benchmark mapping", f"{facts['fvb_overall_n']} funds mapped to 7 indices; {len(facts['unmapped_funds'])} unmapped"],
        ],
        0.55,
        1.3,
        12.2,
        col_fractions=[0.28, 0.72],
        row_height=0.46,
        font_pt=14,
    )
    _add_bullets(
        sd,
        [
            f"Data authenticity (project brief, p. 21): \"{AUTHENTICITY_QUOTE}\"",
            "NAV and investor findings describe this dataset, not live markets or real investors.",
        ],
        0.65, sd_bottom + 0.25, 12.0, 7.3 - (sd_bottom + 0.25), font_size=14, max_chars=600,
    )
    _set_notes(sd, "Every analytical figure comes from the 10 provided CSV files. Industry totals are quoted from the project brief. " + AUTHENTICITY_PLAIN)

    # 4. Architecture
    s3 = prs.slides.add_slide(blank)
    t3, _, n3 = _slide_copy(
        2,
        "End-to-End Pipeline Processes 10 Datasets into Actionable Insights",
        [],
        f"Our pipeline ingests {facts['cleaning']['total_raw_rows']:,} raw rows across 10 CSVs, expands NAV history to {facts['nav_total_actual']:,} rows, and loads {len(facts['schema_tables'])} SQLite tables.",
    )
    _add_slide_header(s3, f"Architecture: {t3}", sw)
    stages = [
        ("Raw CSVs", f"{len(facts['dataset_rows'])} files\n{facts['cleaning']['total_raw_rows']:,} rows"),
        ("Cleaning", f"{facts['cleaning']['total_cleaned_rows']:,} rows\n+{facts['nav_filled_actual']:,} filled"),
        ("SQLite Schema", f"{len(facts['schema_tables'])} tables\n2 dim, {len(facts['schema_tables']) - 2} fact"),
        ("Analytics", f"{facts['nav_n_funds']} funds\nVaR, HHI, Score"),
        ("Outputs", "Dashboards, PDF,\nPPTX, Recommender"),
    ]
    box_w, box_h, gap, start_x, y_box = 2.05, 1.55, 0.48, 0.55, 2.35
    for idx, (label, sub) in enumerate(stages):
        x = start_x + idx * (box_w + gap)
        shp = s3.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y_box), Inches(box_w), Inches(box_h))
        shp.fill.solid()
        shp.fill.fore_color.rgb = NAVY_PPT if idx in (0, 2, 4) else TEAL_PPT
        shp.line.fill.background()
        p = shp.text_frame.paragraphs[0]
        p.text = label
        p.font.name = "Calibri"
        p.font.size = Pt(18)
        p.font.bold = True
        p.font.color.rgb = WHITE_PPT
        p.alignment = PP_ALIGN.CENTER

        sub_tb = s3.shapes.add_textbox(Inches(x), Inches(y_box + box_h + 0.15), Inches(box_w), Inches(1.0))
        sp = sub_tb.text_frame.paragraphs[0]
        sp.text = sub
        sp.font.name = "Calibri"
        sp.font.size = Pt(16)
        sp.font.color.rgb = TEXT_PPT
        sp.alignment = PP_ALIGN.CENTER

        if idx < len(stages) - 1:
            arr = s3.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + box_w + 0.08), Inches(y_box + 0.58), Inches(0.32), Inches(0.38))
            arr.fill.solid()
            arr.fill.fore_color.rgb = TEAL_PPT
            arr.line.fill.background()
    _add_bullets(
        s3,
        [
            f"{facts['cleaning']['total_validation_failures']} validation failures across {facts['cleaning']['total_raw_rows']:,} raw rows.",
            f"{facts['nav_filled_actual']:,} forward-filled NAV rows are flagged and excluded from return metrics.",
        ],
        0.65, 5.6, 12.0, 1.4, font_size=18,
    )
    _set_notes(s3, n3)

    # 5. EDA highlights: industry trends
    s5 = prs.slides.add_slide(blank)
    t5, b5, n5 = _slide_copy(
        4,
        f"SBI Leads With {facts['sbi_latest_lc']:.1f}L Cr of {facts['total_aum_latest_lc']:.1f}L Cr Across 10 Tracked Houses",
        [
            f"SBI MF holds {facts['sbi_latest_lc']:.2f} lakh crore INR ({facts['sbi_share_pct']:.1f}% of 10 tracked fund houses) as of {facts['aum_latest_date']}.",
            f"Monthly SIP inflows surged {facts['sip_growth_pct']:.1f}% to {facts['sip_peak_crore']:,.0f} crore INR ({facts['sip_peak_month']}).",
        ],
        f"AUM of the 10 tracked fund houses reached {facts['total_aum_latest_lc']:.2f} lakh crore INR on {facts['aum_latest_date']}, with SBI MF holding {facts['sbi_share_pct']:.1f}%. SIP inflows peaked at {facts['sip_peak_crore']:,.0f} crore INR.",
    )
    _add_slide_header(s5, f"EDA: {t5}", sw)
    _add_picture_fit(s5, facts["charts"]["02_aum_grouped_bar"], 0.55, 1.3, 6.0, 4.3)
    _add_picture_fit(s5, facts["charts"]["03_sip_inflow_trend"], 6.75, 1.3, 6.0, 4.3)
    _add_bullets(s5, b5, 0.65, 5.75, 12.0, 1.4, font_size=15, max_bullets=2)
    _set_notes(s5, n5)

    # 6. EDA highlights: investors and geography
    s7 = prs.slides.add_slide(blank)
    t7, b7, n7 = _slide_copy(
        6,
        f"{facts['top_age_group']} Investors and {facts['top_sip_state']} Drive Retail SIP Volume",
        [
            f"{facts['top_age_group']} leads ({facts['top_age_pct']:.1f}% of {facts['tx_count']:,} transactions); {facts['top_sip_state']} leads SIPs ({facts['top_sip_state_crore']:.1f} Cr INR).",
            f"KYC pending rate is {facts['investor_extras']['kyc_pending_pct_overall']:.1f}% overall; {facts['top_payment_mode']} leads payment modes ({facts['top_payment_pct']:.1f}%).",
        ],
        f"We analyzed {facts['tx_count']:,} transactions from {facts['tx_unique_investors']:,} investors. Age group {facts['top_age_group']} accounts for {facts['top_age_pct']:.1f}% and {facts['top_sip_state']} leads SIP value.",
    )
    _add_slide_header(s7, f"EDA: {t7}", sw)
    _add_picture_fit(s7, facts["charts"]["05_age_group_pie"], 0.55, 1.3, 5.9, 4.35)
    _add_picture_fit(s7, facts["charts"]["08_sip_by_state"], 6.75, 1.3, 6.0, 4.35)
    _add_bullets(s7, b7, 0.65, 5.8, 12.0, 1.4, font_size=15, max_bullets=2)
    _set_notes(s7, n7)

    # 7. Performance metrics: scorecard
    s8 = prs.slides.add_slide(blank)
    t8, b8, n8 = _slide_copy(
        7,
        f"{_short_scheme(facts['top_fund']['scheme_name'], 36)} Tops Composite Scorecard ({facts['top_fund']['score']:.1f})",
        [
            "Weights: 30% 3-yr CAGR, 25% Sharpe, 20% Alpha, 15% Expense, 10% Drawdown.",
            f"Top fund achieves {facts['top_fund']['cagr_3yr_pct']:.2f}% 3-yr CAGR and {facts['top_fund']['sharpe']:.2f} Sharpe.",
        ],
        f"The top-ranked scheme scores {facts['top_fund']['score']:.2f} out of 100 with {facts['top_fund']['cagr_3yr_pct']:.2f}% 3-year CAGR and {facts['top_fund']['sharpe']:.2f} Sharpe ratio.",
    )
    _add_slide_header(s8, f"Performance: {t8}", sw)
    top6 = facts["top10_scorecard"].head(6)
    s8_rows = [
        [
            f"{int(r['rank'])}",
            _short_scheme(r["scheme_name"], 38),
            f"{r['cagr_3yr_pct']:.2f}",
            f"{r['sharpe']:.2f}",
            f"{r['alpha_annual_pct']:.2f}",
            f"{r['expense_ratio_pct']:.2f}",
            f"{r['score']:.2f}",
        ]
        for _, r in top6.iterrows()
    ]
    s8_bottom_y = _add_ppt_table(
        s8,
        ["#", "Scheme", "3Y CAGR %", "Sharpe", "Alpha %", "Exp %", "Score"],
        s8_rows,
        0.55,
        1.3,
        12.2,
        col_fractions=[0.06, 0.38, 0.12, 0.10, 0.11, 0.10, 0.13],
        row_height=0.50,
        right_cols={0, 2, 3, 4, 5, 6},
        font_pt=13,
    )
    _add_bullets(s8, b8, 0.65, s8_bottom_y + 0.22, 12.0, 7.2 - (s8_bottom_y + 0.22), font_size=15, max_bullets=2)
    _set_notes(s8, n8)

    # 8. Performance metrics: risk and benchmarks
    s10 = prs.slides.add_slide(blank)
    _add_slide_header(s10, "Performance: Tail Risk and Benchmark Comparison", sw)
    top5_var = facts["top10_var"].head(5)
    v_rows = [
        [f"{int(r['var_rank'])}", _short_scheme(r["scheme_name"], 40), f"{r['var_95_pct']:.2f}", f"{r['cvar_95_pct']:.2f}", f"{r['worst_day_pct']:.2f}"]
        for _, r in top5_var.iterrows()
    ]
    v_bottom_y = _add_ppt_table(
        s10,
        ["#", "Scheme", "VaR 95%", "CVaR 95%", "Worst %"],
        v_rows,
        0.55,
        1.4,
        5.9,
        col_fractions=[0.08, 0.44, 0.16, 0.16, 0.16],
        row_height=0.52,
        right_cols={0, 2, 3, 4},
        font_pt=12,
    )
    _add_picture_fit(s10, facts["charts"]["benchmark_comparison"], 6.6, 1.3, 6.4, 3.75)
    _add_bullets(
        s10,
        [
            f"Highest 95% daily VaR: {_short_scheme(facts['worst_var_fund']['scheme_name'], 40)} ({facts['worst_var_fund']['var_95_pct']:.2f}%).",
            f"{facts['fvb_overall_beat']} of {facts['fvb_overall_n']} mapped funds ({facts['fvb_overall_beat_pct']:.2f}%) beat their own benchmark's 3-yr CAGR in the supplied dataset.",
            f"Top-5 tracking error vs. NIFTY50 and NIFTY100: {facts['te_min']:.2f}% to {facts['te_max']:.2f}%.",
            f"Sector HHI across {facts['hhi_n_funds']} schemes ranges from {facts['least_conc']['hhi_sector']:,.0f} to {facts['most_conc']['hhi_sector']:,.0f}.",
        ],
        0.65, 5.25, 12.0, 2.0, font_size=16, max_chars=200,
    )
    _set_notes(s10, "VaR and CVaR are historical daily figures. Benchmark results describe the supplied dataset, where fund NAVs have near-zero beta to the indices.")

    # 9-10. Dashboard screenshots, two pages per slide
    for first in (0, 2):
        pages = DASHBOARD_PAGES[first:first + 2]
        sd_ = prs.slides.add_slide(blank)
        _add_slide_header(sd_, f"Power BI Dashboard: {pages[0][1]} and {pages[1][1]}", sw)
        for x, (fname, page, caption) in zip((0.35, 6.76), pages):
            _add_picture_fit(sd_, require_file(DASHBOARD_DIR / fname), x, 1.45, 6.22, 3.9)
            _add_bullets(sd_, [f"{page}: {caption}"], x + 0.1, 5.55, 6.0, 1.4, font_size=14, max_chars=200)
        _set_notes(sd_, "Screenshots exported from dashboard/bluestock_mf_dashboard.pbix.")

    # 11. Key findings (with recommender, limitations and next steps)
    s11 = prs.slides.add_slide(blank)
    _add_slide_header(s11, "Key Findings, Limitations and Next Steps", sw)
    picks = "; ".join(
        f"{level}: {_short_scheme(facts['rec_tables'][level].iloc[0]['scheme_name'], 60)}"
        for level in ["Low", "Moderate", "High"]
    )
    _add_bullets(
        s11,
        [
            f"SBI MF holds {facts['sbi_share_pct']:.1f}% of AUM across the {facts['aum_n_houses']} tracked fund houses.",
            f"Monthly SIP inflows peaked at {facts['sip_peak_crore']:,.0f} crore INR; folios grew {facts['folio_multiple']:.2f}x.",
            f"{_short_scheme(facts['top_fund']['scheme_name'], 40)} tops the composite scorecard ({facts['top_fund']['score']:.2f}/100).",
            "Small-cap schemes dominate the tail-risk ranking.",
            f"Recommender, top Sharpe pick by risk appetite. {picks}.",
        ],
        0.55, 1.4, 6.0, 4.9, font_size=16, max_chars=300,
    )
    _add_bullets(
        s11,
        [
            f"Limits: {facts['nav_years']:.2f} years of NAVs; median |beta| {facts['median_abs_beta']:.2f}, so alpha and beta carry little meaning.",
            f"SIP dates are not monthly, so the {facts['at_risk_default_pct']:.1f}% at-risk flag is not a churn measure.",
            "Next: validate against live AMFI NAVs and collect SIP mandate dates.",
            "Next: publish the Power BI dashboard with scheduled refresh; host the Streamlit app.",
        ],
        6.85, 1.4, 5.9, 4.9, font_size=16, max_chars=300,
    )
    _add_bullets(
        s11,
        ["NAVs are simulated from real anchors and investor transactions are synthetic. " + NOT_ADVICE],
        0.55, 6.45, 12.2, 0.8, font_size=14, max_bullets=1, max_chars=300,
    )
    _set_notes(s11, AUTHENTICITY_PLAIN + " " + NOT_ADVICE)

    # 12. Thank you
    s12 = prs.slides.add_slide(blank)
    bg12 = s12.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), sw, Inches(7.5))
    bg12.fill.solid()
    bg12.fill.fore_color.rgb = NAVY_PPT
    bg12.line.fill.background()
    tf12 = s12.shapes.add_textbox(Inches(1.2), Inches(2.3), Inches(10.9), Inches(3.0)).text_frame
    tf12.word_wrap = True
    for idx, (text, size, color) in enumerate([
        ("Thank You", 48, WHITE_PPT),
        ("Questions?", 24, TEAL_PPT),
        (", ".join(facts["team"]), 18, LIGHT_BG_PPT),
    ]):
        para = tf12.paragraphs[0] if idx == 0 else tf12.add_paragraph()
        para.text = text
        para.alignment = PP_ALIGN.CENTER
        para.font.name = "Calibri"
        para.font.size = Pt(size)
        para.font.bold = idx == 0
        para.font.color.rgb = color
        para.space_after = Pt(16)
    _set_notes(s12, "Thank you. Questions are welcome.")
    assert len(prs.slides) == 12, f"Expected 12 slides, built {len(prs.slides)}"

    _validate_slide_bounds(prs)
    prs.save(str(out_path))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Build Final_Report.pdf, Presentation.pptx, or dump facts JSONs.")
    parser.add_argument(
        "--dump-facts",
        action="store_true",
        help="Write reports/facts/<key>.json for all 14 keys and exit.",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Run unit tests for prettify_numbers() and exit.",
    )
    args = parser.parse_args()

    if args.selftest:
        _selftest_prettify()
        return

    facts = collect_facts()
    if args.dump_facts:
        written = dump_facts(facts)
        print(f"Wrote {len(written)} facts JSON files to {FACTS_DIR}")
        return

    pdf_path = REPORTS_DIR / "Final_Report.pdf"
    pptx_path = REPORTS_DIR / "Presentation.pptx"
    build_pdf(facts, pdf_path)
    build_pptx(facts, pptx_path)
    print(pdf_path)
    print(pptx_path)


if __name__ == "__main__":
    main()
