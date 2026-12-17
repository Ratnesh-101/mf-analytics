"""Analytical helpers for mutual fund report generation and facts export."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

DEFAULT_BENCHMARK_MAP = {
    "NIFTY 100 TRI": "NIFTY100",
    "BSE 250 SmallCap TRI": "BSE_SMALLCAP",
    "NIFTY Midcap 150 TRI": "NIFTY_MIDCAP150",
    "NIFTY 500 TRI": "NIFTY500",
    "CRISIL Liquid Fund AI Index": "CRISIL_LIQUID",
    "CRISIL Dynamic Gilt Index": "CRISIL_GILT",
    "NIFTY 50 TRI": "NIFTY50",
}

_AUDIT_COLUMNS = ["location", "matched_word", "line_no", "snippet"]
_SNIPPET_LIMIT = 140


def compute_cohorts(tx: pd.DataFrame, fund_names: pd.Series) -> dict[str, pd.DataFrame]:
    """Group investors into year and half-year cohorts by their first transaction date."""
    df = tx.assign(transaction_date=pd.to_datetime(tx["transaction_date"]))

    first_txn = df.groupby("investor_id")["transaction_date"].min()
    year_labels = first_txn.dt.year.astype(str).rename("cohort")
    half_labels = (
        first_txn.dt.year.astype(str) + "-H" + np.where(first_txn.dt.month <= 6, "1", "2")
    ).rename("cohort")

    def build(labels: pd.Series) -> pd.DataFrame:
        counts = labels.value_counts().sort_index().rename_axis("cohort")

        buys = df.loc[df["transaction_type"].isin(["SIP", "Lumpsum"])].assign(
            cohort=lambda d: d["investor_id"].map(labels)
        )
        sips = buys.loc[buys["transaction_type"] == "SIP"]

        sip_avg = sips.groupby("cohort")["amount_inr"].mean().round(2)
        buy_cr = (buys.groupby("cohort")["amount_inr"].sum() / 1e7).round(2)
        buy_counts = buys.groupby("cohort").size()

        fund_counts = buys.groupby(["cohort", "amfi_code"]).size().rename("n").reset_index()
        top = (
            fund_counts.sort_values("n", ascending=False, kind="stable")
            .drop_duplicates("cohort")
            .set_index("cohort")
        )
        top_names = top["amfi_code"].map(fund_names).fillna("Unknown")
        top_share = (top["n"] / buy_counts * 100.0).round(2)

        table = pd.DataFrame({"n_investors": counts})
        table["avg_sip_inr"] = sip_avg
        table["total_invested_cr"] = buy_cr
        table["top_fund_preference"] = top_names
        table["top_fund_share_pct"] = top_share
        table = table.fillna(
            {
                "avg_sip_inr": 0.0,
                "total_invested_cr": 0.0,
                "top_fund_preference": "N/A",
                "top_fund_share_pct": 0.0,
            }
        )
        return table.reset_index()

    return {"year": build(year_labels), "half": build(half_labels)}


def sip_gap_sensitivity(
    sip_cont: pd.DataFrame, thresholds: tuple[int, ...] = (35, 45, 60, 75, 90)
) -> pd.DataFrame:
    """Compute at-risk SIP investor counts and shares across gap-day thresholds."""
    n_eligible = len(sip_cont)
    th = np.asarray(sorted(thresholds), dtype="int64")
    gaps = sip_cont["avg_gap_days"].to_numpy(dtype="float64")
    flagged = (gaps[:, None] > th[None, :]).sum(axis=0).astype("int64")
    if n_eligible:
        pct = np.round(flagged / n_eligible * 100.0, 1)
    else:
        pct = np.zeros(len(th), dtype="float64")
    return pd.DataFrame(
        {"threshold_days": th, "investors_flagged": flagged, "pct_of_eligible": pct}
    )


def _month_str(v) -> str:
    return v.strftime("%Y-%m-%d") if hasattr(v, "strftime") else str(v)


def index_stats(bench: pd.DataFrame) -> pd.DataFrame:
    """Compute full-period and 3-year return, CAGR, volatility, and max drawdown per index."""
    b = bench.loc[:, ["date", "index_name", "close_value"]].copy()
    b["date"] = pd.to_datetime(b["date"])
    b = b.sort_values(["index_name", "date"], kind="mergesort").reset_index(drop=True)

    g = b.groupby("index_name", sort=True)
    n_days = g["close_value"].size() - 1
    first_close = g["close_value"].first()
    last_close = g["close_value"].last()

    b["ret"] = b["close_value"] / g["close_value"].shift(1) - 1.0
    vol = b.groupby("index_name", sort=True)["ret"].std(ddof=1) * np.sqrt(252.0) * 100.0

    b["dd"] = b["close_value"] / g["close_value"].cummax() - 1.0
    mdd = b.groupby("index_name", sort=True)["dd"].min() * 100.0

    # 3-year window: last 757 observations per index (all rows if group is smaller)
    w = b.groupby("index_name").tail(757)
    g3 = w.groupby("index_name", sort=True)
    n3_days = g3["close_value"].size() - 1
    first3 = g3["close_value"].first()
    last3 = g3["close_value"].last()

    out = pd.DataFrame(
        {
            "n_days": n_days,
            "total_return_full_pct": (last_close / first_close - 1.0) * 100.0,
            "total_return_3yr_pct": (last3 / first3 - 1.0) * 100.0,
            "cagr_full_pct": ((last_close / first_close) ** (252.0 / n_days) - 1.0) * 100.0,
            "cagr_3yr_pct": ((last3 / first3) ** (252.0 / n3_days) - 1.0) * 100.0,
            "ann_volatility_pct": vol,
            "max_drawdown_pct": mdd,
        }
    ).rename_axis("index_name").reset_index()

    fcols = [
        "total_return_full_pct",
        "total_return_3yr_pct",
        "cagr_full_pct",
        "cagr_3yr_pct",
        "ann_volatility_pct",
        "max_drawdown_pct",
    ]
    out[fcols] = out[fcols].round(2)
    return out.loc[:, ["index_name", "n_days"] + fcols]


def map_benchmarks(
    fund_master: pd.DataFrame, mapping: dict[str, str] | None = None
) -> pd.DataFrame:
    """Attach mapped index_name column to fund_master using DEFAULT_BENCHMARK_MAP."""
    fm = fund_master.copy()
    m = DEFAULT_BENCHMARK_MAP if mapping is None else mapping
    fm["index_name"] = fm["benchmark"].map(m)
    return fm


def fund_vs_own_benchmark(
    scorecard: pd.DataFrame, fm_mapped: pd.DataFrame, index_stats_df: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Compare each fund's 3-year CAGR against its own mapped benchmark."""
    sc = scorecard.loc[:, ["amfi_code", "scheme_name", "cagr_3yr_pct"]].copy()
    fm = fm_mapped.loc[:, ["amfi_code", "index_name"]].copy()
    idx = index_stats_df.loc[:, ["index_name", "cagr_3yr_pct"]].copy()
    idx = idx.rename(columns={"cagr_3yr_pct": "benchmark_cagr_3yr_pct"})

    per = sc.merge(fm, on="amfi_code", how="left").merge(idx, on="index_name", how="left")
    per["excess_pct"] = (per["cagr_3yr_pct"] - per["benchmark_cagr_3yr_pct"]).round(2)
    per["beat"] = (per["excess_pct"] > 0).fillna(False).astype(bool)
    fcols = ["cagr_3yr_pct", "benchmark_cagr_3yr_pct", "excess_pct"]
    per[fcols] = per[fcols].round(2)
    per = per.loc[
        :,
        [
            "amfi_code",
            "scheme_name",
            "index_name",
            "cagr_3yr_pct",
            "benchmark_cagr_3yr_pct",
            "excess_pct",
            "beat",
        ],
    ]

    mapped = per[per["index_name"].notna()]
    by = (
        mapped.groupby("index_name", sort=True, as_index=False)
        .agg(
            n_funds=("beat", "size"),
            n_beating=("beat", "sum"),
            beat_share_pct=("beat", "mean"),
        )
    )
    by["beat_share_pct"] = (by["beat_share_pct"] * 100.0).round(2)
    by = by.loc[:, ["index_name", "n_funds", "n_beating", "beat_share_pct"]]
    return {"per_fund": per, "by_benchmark": by}


def investor_extras(tx: pd.DataFrame) -> dict:
    """Compute supplemental investor demographics, income, KYC, city SIP, and redemption metrics."""
    t = tx.copy()
    t["_kyc_pending"] = t["kyc_status"] == "Pending"

    med_age = t.groupby("age_group")["annual_income_lakh"].median().round(2).to_dict()
    med_tier = t.groupby("city_tier")["annual_income_lakh"].median().round(2).to_dict()

    sip = t.loc[t["transaction_type"] == "SIP"]
    mean_sip = sip.groupby("payment_mode")["amount_inr"].mean().round(2).to_dict()

    kyc_overall = round(float(t["_kyc_pending"].mean() * 100.0), 2)
    kyc_tier = (t.groupby("city_tier")["_kyc_pending"].mean() * 100.0).round(2).to_dict()

    city_sip = sip.groupby("city")["amount_inr"].sum() / 1e7
    top5 = (
        city_sip.sort_values(ascending=False)
        .head(5)
        .round(2)
        .rename("sip_cr")
        .rename_axis("city")
        .reset_index()
        .loc[:, ["city", "sip_cr"]]
        .to_dict("records")
    )

    red_amt = t.loc[t["transaction_type"] == "Redemption", "amount_inr"].sum()
    total_amt = t["amount_inr"].sum()
    red_share = round(float(red_amt / total_amt * 100.0), 2)

    return {
        "median_income_by_age_group": med_age,
        "median_income_by_city_tier": med_tier,
        "mean_sip_by_payment_mode": mean_sip,
        "kyc_pending_pct_overall": kyc_overall,
        "kyc_pending_pct_by_city_tier": kyc_tier,
        "top5_cities_by_sip_cr": top5,
        "redemption_share_of_total_amount_pct": red_share,
        "unique_investors": int(t["investor_id"].nunique()),
    }


def holdings_extras(h: pd.DataFrame) -> dict:
    """Compute top-10 stocks by market value and concentration share."""
    agg = (
        h.groupby("stock_symbol", sort=True)
        .agg(
            stock_name=("stock_name", "first"),
            total_market_value_cr=("market_value_cr", "sum"),
            n_funds=("amfi_code", "nunique"),
        )
        .reset_index()
        .sort_values("total_market_value_cr", ascending=False)
        .reset_index(drop=True)
    )

    total_mv = agg["total_market_value_cr"].sum()
    top10 = agg.head(10).copy()
    share = round(float(top10["total_market_value_cr"].sum() / total_mv * 100.0), 2)
    top10["total_market_value_cr"] = top10["total_market_value_cr"].round(2)
    top10 = top10.loc[:, ["stock_symbol", "stock_name", "total_market_value_cr", "n_funds"]]

    return {
        "top10_stocks": top10.to_dict("records"),
        "n_distinct_stocks": int(h["stock_symbol"].nunique()),
        "top10_share_of_market_value_pct": share,
    }


def folio_split(f: pd.DataFrame) -> dict:
    """Summarize industry folio counts, category shares, and growth multiples."""
    cols = [
        "total_folios_crore",
        "equity_folios_crore",
        "debt_folios_crore",
        "hybrid_folios_crore",
        "others_folios_crore",
    ]
    seg = {
        "equity": "equity_folios_crore",
        "debt": "debt_folios_crore",
        "hybrid": "hybrid_folios_crore",
        "others": "others_folios_crore",
    }

    fs = f.assign(_month_sort=pd.to_datetime(f["month"])).sort_values("_month_sort")
    first = fs.iloc[0]
    last = fs.iloc[-1]

    first_values = {c: round(float(first[c]), 2) for c in cols}
    last_values = {c: round(float(last[c]), 2) for c in cols}
    first_share = {
        k: round(float(first[c] / first["total_folios_crore"] * 100.0), 2)
        for k, c in seg.items()
    }
    last_share = {
        k: round(float(last[c] / last["total_folios_crore"] * 100.0), 2)
        for k, c in seg.items()
    }
    growth = {
        k: round(float(last[c] / first[c]), 2)
        for k, c in dict(total="total_folios_crore", **seg).items()
    }

    return {
        "first_month": _month_str(first["month"]),
        "last_month": _month_str(last["month"]),
        "first_values": first_values,
        "last_values": last_values,
        "first_share_pct": first_share,
        "last_share_pct": last_share,
        "growth_multiple": growth,
    }


def house_summary(
    fm: pd.DataFrame, scorecard: pd.DataFrame, aum: pd.DataFrame
) -> pd.DataFrame:
    """Aggregate fund count, mean expense ratio, mean score, latest AUM, and AUM CAGR by fund house."""
    a = aum.copy()
    a["date"] = pd.to_datetime(a["date"])
    a = a.sort_values(["fund_house", "date"], kind="mergesort")

    ga = a.groupby("fund_house", sort=True)
    first_aum = ga["aum_lakh_crore"].first()
    last_aum = ga["aum_lakh_crore"].last()
    years = (ga["date"].last() - ga["date"].first()).dt.days / 365.25
    aum_cagr = ((last_aum / first_aum) ** (1.0 / years) - 1.0) * 100.0

    out = pd.DataFrame(
        {
            "n_funds": fm.groupby("fund_house", sort=True).size(),
            "mean_expense_ratio_pct": fm.groupby("fund_house", sort=True)["expense_ratio_pct"].mean(),
            "mean_score": scorecard.groupby("fund_house", sort=True)["score"].mean(),
            "latest_aum_lakh_crore": last_aum,
            "aum_cagr_pct": aum_cagr,
        }
    ).rename_axis("fund_house").reset_index()

    out = out.sort_values("latest_aum_lakh_crore", ascending=False).reset_index(drop=True)
    fcols = ["mean_expense_ratio_pct", "mean_score", "latest_aum_lakh_crore", "aum_cagr_pct"]
    out[fcols] = out[fcols].round(2)
    return out.loc[:, ["fund_house", "n_funds"] + fcols]


def reported_vs_computed(scorecard: pd.DataFrame, perf: pd.DataFrame) -> dict:
    """Compare computed scorecard metrics against reported 07_scheme_performance.csv values."""
    sc = scorecard.loc[:, ["amfi_code", "rank", "cagr_3yr_pct", "sharpe"]].copy()
    pf = perf.loc[:, ["amfi_code", "return_3yr_pct", "morningstar_rating", "sharpe_ratio"]].copy()
    m = sc.merge(pf, on="amfi_code", how="inner")

    rho_cagr = m["cagr_3yr_pct"].corr(m["return_3yr_pct"], method="spearman")
    rho_sharpe = m["sharpe"].corr(m["sharpe_ratio"], method="spearman")

    ordered = m.sort_values("rank", ascending=True)
    top10 = ordered.head(10)
    bottom10 = ordered.tail(10)

    return {
        "spearman_cagr_3yr": round(float(rho_cagr), 2),
        "spearman_sharpe": round(float(rho_sharpe), 2),
        "mean_rating_top10": round(float(top10["morningstar_rating"].mean()), 2),
        "mean_rating_bottom10": round(float(bottom10["morningstar_rating"].mean()), 2),
    }


def _make_snippet(line: str) -> str:
    trimmed = line.strip()
    if len(trimmed) > _SNIPPET_LIMIT:
        return trimmed[:_SNIPPET_LIMIT] + "..."
    return trimmed


def audit_banned_words(
    texts: dict[str, str], banned: tuple[str, ...] = ("synthetic",)
) -> pd.DataFrame:
    """Scan named text blocks for banned words and return matches with line numbers."""
    patterns = [re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE) for term in banned]
    records: list[dict] = []
    for location, content in texts.items():
        lines = content.splitlines() or [""]
        for line_no, line in enumerate(lines, start=1):
            for pattern in patterns:
                for match in pattern.finditer(line):
                    records.append(
                        {
                            "location": location,
                            "matched_word": match.group(0),
                            "line_no": line_no,
                            "snippet": _make_snippet(line),
                        }
                    )
    return pd.DataFrame(records, columns=_AUDIT_COLUMNS)
