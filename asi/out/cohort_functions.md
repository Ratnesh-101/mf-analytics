```python
import numpy as np
import pandas as pd


def compute_cohorts(tx: pd.DataFrame, fund_names: pd.Series) -> dict[str, pd.DataFrame]:
    df = tx.assign(transaction_date=pd.to_datetime(tx["transaction_date"]))

    # one cohort label per investor, based on their first transaction overall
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
    n_eligible = len(sip_cont)
    th = np.asarray(sorted(thresholds), dtype="int64")
    gaps = sip_cont["avg_gap_days"].to_numpy(dtype="float64")
    # broadcast gaps (n,1) against thresholds (1,t): strict > count per threshold
    flagged = (gaps[:, None] > th[None, :]).sum(axis=0).astype("int64")
    if n_eligible:
        pct = np.round(flagged / n_eligible * 100.0, 1)
    else:
        pct = np.zeros(len(th), dtype="float64")
    return pd.DataFrame(
        {"threshold_days": th, "investors_flagged": flagged, "pct_of_eligible": pct}
    )
```

- Cohorts are assigned per investor by their earliest transaction across all types (redemptions included); that investor's SIP/Lumpsum rows then roll up to the cohort.
- Top-fund ties break to the lowest `amfi_code` (stable first-max); unmapped codes fall back to "Unknown", zero-buy cohorts get "N/A" with 0.0 metrics.
- `sip_gap_sensitivity` uses one broadcasted strict-`>` comparison (NaN gaps are simply not flagged); an empty `sip_cont` yields all-zero percentages.
- Inputs are never mutated (`assign`/`.loc` produce fresh frames); both outputs carry a clean 0..n-1 `RangeIndex` with the exact required column order.
