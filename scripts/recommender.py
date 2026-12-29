"""Risk-appetite fund recommender: top funds by Sharpe ratio (Rf = 0)."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "processed"

RISK_MAP = {
    "Low": ["Low"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}


def sharpe_ratios() -> pd.Series:
    """Full-period annualised Sharpe of daily returns, trading days only."""
    nav = pd.read_csv(DATA / "02_nav_history.csv", parse_dates=["date"])
    nav = nav[nav["is_filled"] == 0].sort_values(["amfi_code", "date"])
    returns = nav.groupby("amfi_code")["nav"].pct_change()
    stats = returns.groupby(nav["amfi_code"]).agg(["mean", "std"])
    return (stats["mean"] / stats["std"] * np.sqrt(252)).rename("sharpe")


def recommend(risk_appetite: str, top_n: int = 3) -> pd.DataFrame:
    key = str(risk_appetite).strip().title()
    if key not in RISK_MAP:
        raise ValueError(f"Invalid risk_appetite {risk_appetite!r}. Choose from {list(RISK_MAP)}")

    perf = pd.read_csv(DATA / "07_scheme_performance.csv")
    score = pd.read_csv(DATA / "fund_scorecard.csv")[["amfi_code", "rank", "cagr_3yr_pct"]]
    df = perf[
        ["amfi_code", "scheme_name", "fund_house", "category", "risk_grade",
         "expense_ratio_pct", "max_drawdown_pct"]
    ].merge(score, on="amfi_code").join(sharpe_ratios(), on="amfi_code")

    df = df[df["risk_grade"].isin(RISK_MAP[key])].nlargest(top_n, "sharpe")
    df = df.rename(columns={"rank": "scorecard_rank"}).reset_index(drop=True)
    df.insert(0, "pick", range(1, len(df) + 1))
    cols = ["pick", "scorecard_rank", "scheme_name", "fund_house", "category", "risk_grade",
            "sharpe", "cagr_3yr_pct", "expense_ratio_pct", "max_drawdown_pct"]
    return df[cols].round(2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("appetite", nargs="?", help="Low, Moderate or High (default: all three)")
    parser.add_argument("--risk", help="same as the positional argument")
    parser.add_argument("--top", type=int, default=3)
    args = parser.parse_args()

    grades = pd.read_csv(DATA / "07_scheme_performance.csv")["risk_grade"]
    print("risk_grade values:", grades.value_counts().to_dict())
    print("Mapping:")
    for appetite, mapped in RISK_MAP.items():
        print(f"  {appetite:<8} -> {' + '.join(mapped)}")

    chosen = args.appetite or args.risk
    for appetite in [chosen] if chosen else RISK_MAP:
        try:
            table = recommend(appetite, args.top)
        except ValueError as exc:
            raise SystemExit(f"Error: {exc}")
        print(f"\n{appetite.title()} risk appetite, top {len(table)} by Sharpe (Rf = 0)")
        print(table[["pick", "scheme_name", "risk_grade", "sharpe", "cagr_3yr_pct"]].to_string(index=False))
    print("\nHistorical data only; not investment advice.")


if __name__ == "__main__":
    main()
