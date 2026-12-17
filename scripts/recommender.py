"""Simple risk-appetite-based mutual fund recommender CLI and module."""

import argparse
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
SCORECARD_PATH = BASE / "data" / "processed" / "fund_scorecard.csv"
PERFORMANCE_PATH = BASE / "data" / "processed" / "07_scheme_performance.csv"

# Data contains 5 risk_grade values (Low, Moderate, Moderately High, High, Very High);
# users choose among 3 simplified risk appetites mapped below.
RISK_MAP = {
    "Low": ["Low"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}

OUTPUT_COLUMNS = [
    "rank",
    "scheme_name",
    "fund_house",
    "category",
    "risk_grade",
    "sharpe",
    "cagr_3yr_pct",
    "expense_ratio_pct",
    "max_drawdown_pct",
]


def _normalize_risk_appetite(risk_appetite: str) -> str:
    """Validate and normalize risk_appetite case-insensitively."""
    if not isinstance(risk_appetite, str):
        raise ValueError(
            f"Invalid risk_appetite {risk_appetite!r}. Allowed choices: {list(RISK_MAP)}"
        )
    lookup = {k.lower(): k for k in RISK_MAP}
    key = risk_appetite.strip().lower()
    if key not in lookup:
        raise ValueError(
            f"Invalid risk_appetite {risk_appetite!r}. Allowed choices: {list(RISK_MAP)}"
        )
    return lookup[key]


def recommend(risk_appetite: str, top_n: int = 3) -> pd.DataFrame:
    """Return top_n funds for a given risk appetite, ranked by computed Sharpe (Rf=6.5%).

    Maps the user's 3-level risk appetite (Low, Moderate, High) onto the 5 dataset
    risk_grade values via RISK_MAP:
      - Low -> Low
      - Moderate -> Moderate, Moderately High
      - High -> High, Very High
    """
    canonical_risk = _normalize_risk_appetite(risk_appetite)
    allowed_grades = RISK_MAP[canonical_risk]

    scorecard = pd.read_csv(SCORECARD_PATH)
    perf = pd.read_csv(PERFORMANCE_PATH, usecols=["amfi_code", "risk_grade"])

    merged = scorecard.merge(perf, on="amfi_code", how="inner")
    filtered = merged[merged["risk_grade"].isin(allowed_grades)].copy()
    ranked = filtered.sort_values("sharpe", ascending=False).head(top_n)

    cols = [c for c in OUTPUT_COLUMNS if c in ranked.columns]
    out = ranked[cols].rename(columns={"rank": "scorecard_rank"}).round(2).reset_index(drop=True)
    out.insert(0, "pick", range(1, len(out) + 1))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Recommend top mutual funds by risk appetite and Sharpe ratio."
    )
    parser.add_argument(
        "--risk",
        type=str,
        default=None,
        help="Risk appetite: Low, Moderate, or High",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=3,
        help="Number of funds to recommend (default: 3)",
    )
    args = parser.parse_args()

    risk_input = args.risk
    if risk_input is None:
        risk_input = input("Enter risk appetite (Low / Moderate / High): ")

    try:
        canonical_risk = _normalize_risk_appetite(risk_input)
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}")
    df = recommend(canonical_risk, top_n=args.top)

    print(
        f"Top {len(df)} funds for {canonical_risk} risk appetite "
        "(ranked by Sharpe ratio, Rf = 6.5%)"
    )
    if df.empty:
        print("No matching funds found.")
    else:
        print(df.to_string(index=False))
    print("Educational output based on historical data; not investment advice.")


if __name__ == "__main__":
    main()
