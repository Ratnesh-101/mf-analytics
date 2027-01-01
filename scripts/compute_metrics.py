"""Compute per-scheme return and risk metrics and the composite scorecard."""

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
RISK_FREE_RATE = 0.065
TRADING_DAYS_PER_YEAR = 252


def compute_cagr(nav_series: pd.Series, years: int) -> float:
    """Return the trailing CAGR (%) over `years` trading years, or NaN if history is too short."""
    n_days = TRADING_DAYS_PER_YEAR * years
    if len(nav_series) - 1 < n_days:
        return np.nan
    nav_start = nav_series.iloc[-1 - n_days]
    nav_end = nav_series.iloc[-1]
    return ((nav_end / nav_start) ** (TRADING_DAYS_PER_YEAR / n_days) - 1) * 100.0


def compute_all_metrics(processed_dir: Path = PROCESSED_DIR) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return the metrics, scorecard, alpha/beta and VaR/CVaR tables from the processed CSVs."""
    fund_master = pd.read_csv(processed_dir / "01_fund_master.csv")
    nav_df = pd.read_csv(processed_dir / "02_nav_history.csv")
    bench_df = pd.read_csv(processed_dir / "10_benchmark_indices.csv")
    _scheme_perf = pd.read_csv(processed_dir / "07_scheme_performance.csv")

    nav_trading = nav_df[nav_df["is_filled"] == 0].copy()
    nav_trading["date"] = pd.to_datetime(nav_trading["date"])
    nav_wide = (
        nav_trading.pivot(index="date", columns="amfi_code", values="nav")
        .sort_index()
    )
    returns_wide = nav_wide.pct_change().dropna(how="all")

    nifty100 = bench_df[bench_df["index_name"] == "NIFTY100"].copy()
    nifty100["date"] = pd.to_datetime(nifty100["date"])
    nifty100 = nifty100.sort_values("date")
    bench_returns = nifty100.set_index("date")["close_value"].pct_change().dropna()

    rf_daily = RISK_FREE_RATE / TRADING_DAYS_PER_YEAR
    rows = []

    for _, fund in fund_master.iterrows():
        code = int(fund["amfi_code"])
        nav_s = nav_wide[code].dropna()
        r = returns_wide[code].dropna()

        cagr_1yr_pct = compute_cagr(nav_s, 1)
        cagr_3yr_pct = compute_cagr(nav_s, 3)
        cagr_since_start_pct = (
            (nav_s.iloc[-1] / nav_s.iloc[0]) ** (TRADING_DAYS_PER_YEAR / (len(nav_s) - 1)) - 1
        ) * 100.0

        excess = r - rf_daily
        sharpe = (excess.mean() / r.std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)
        downside = r[r < 0]
        sortino = (excess.mean() / downside.std(ddof=1)) * np.sqrt(TRADING_DAYS_PER_YEAR)

        aligned = pd.concat([bench_returns.rename("bench"), r.rename("fund")], axis=1).dropna()
        reg = stats.linregress(aligned["bench"], aligned["fund"])
        alpha_daily = float(reg.intercept)
        alpha_annual_pct = alpha_daily * TRADING_DAYS_PER_YEAR * 100.0
        beta = float(reg.slope)
        r_squared = float(reg.rvalue ** 2)
        p_value = float(reg.pvalue)
        std_err = float(reg.stderr)

        max_drawdown_pct = float(((nav_s / nav_s.cummax()) - 1.0).min() * 100.0)

        q5 = float(np.percentile(r, 5))
        q1 = float(np.percentile(r, 1))
        var_95_pct = q5 * 100.0
        cvar_95_pct = float(r[r <= q5].mean() * 100.0)
        var_99_pct = q1 * 100.0
        worst_day_pct = float(r.min() * 100.0)

        rows.append(
            {
                "amfi_code": code,
                "scheme_name": fund["scheme_name"],
                "fund_house": fund["fund_house"],
                "category": fund["category"],
                "expense_ratio_pct": float(fund["expense_ratio_pct"]),
                "n_days": int(len(r)),
                "cagr_1yr_pct": float(cagr_1yr_pct),
                "cagr_3yr_pct": float(cagr_3yr_pct),
                "cagr_since_start_pct": float(cagr_since_start_pct),
                "sharpe": float(sharpe),
                "sortino": float(sortino),
                "alpha_daily": alpha_daily,
                "alpha_annual_pct": float(alpha_annual_pct),
                "beta": beta,
                "r_squared": r_squared,
                "p_value": p_value,
                "std_err": std_err,
                "max_drawdown_pct": max_drawdown_pct,
                "var_95_pct": var_95_pct,
                "cvar_95_pct": cvar_95_pct,
                "var_99_pct": var_99_pct,
                "worst_day_pct": worst_day_pct,
            }
        )

    metrics_df = pd.DataFrame(rows)

    metrics_df["rank_3yr_return"] = metrics_df["cagr_3yr_pct"].rank(pct=True) * 100.0
    metrics_df["rank_sharpe"] = metrics_df["sharpe"].rank(pct=True) * 100.0
    metrics_df["rank_alpha"] = metrics_df["alpha_annual_pct"].rank(pct=True) * 100.0
    metrics_df["rank_expense"] = (-metrics_df["expense_ratio_pct"]).rank(pct=True) * 100.0
    metrics_df["rank_drawdown"] = metrics_df["max_drawdown_pct"].rank(pct=True) * 100.0
    metrics_df["score"] = (
        0.30 * metrics_df["rank_3yr_return"]
        + 0.25 * metrics_df["rank_sharpe"]
        + 0.20 * metrics_df["rank_alpha"]
        + 0.15 * metrics_df["rank_expense"]
        + 0.10 * metrics_df["rank_drawdown"]
    )

    scorecard_df = metrics_df.sort_values(["score", "amfi_code"], ascending=[False, True]).reset_index(drop=True)
    scorecard_df.insert(0, "rank", range(1, len(scorecard_df) + 1))
    scorecard_cols = [
        "rank",
        "amfi_code",
        "scheme_name",
        "fund_house",
        "category",
        "cagr_3yr_pct",
        "sharpe",
        "sortino",
        "alpha_annual_pct",
        "beta",
        "expense_ratio_pct",
        "max_drawdown_pct",
        "rank_3yr_return",
        "rank_sharpe",
        "rank_alpha",
        "rank_expense",
        "rank_drawdown",
        "score",
    ]
    scorecard_df = scorecard_df[scorecard_cols]

    alpha_beta_df = metrics_df[
        [
            "amfi_code",
            "scheme_name",
            "category",
            "alpha_daily",
            "alpha_annual_pct",
            "beta",
            "r_squared",
            "p_value",
            "std_err",
        ]
    ].sort_values("alpha_annual_pct", ascending=False).reset_index(drop=True)

    var_cvar_df = metrics_df[
        [
            "amfi_code",
            "scheme_name",
            "category",
            "n_days",
            "var_95_pct",
            "cvar_95_pct",
            "var_99_pct",
            "worst_day_pct",
        ]
    ].copy()
    for col in ["var_95_pct", "cvar_95_pct", "var_99_pct", "worst_day_pct"]:
        var_cvar_df[col] = var_cvar_df[col].round(4)
    var_cvar_df = var_cvar_df.sort_values("var_95_pct", ascending=True).reset_index(drop=True)
    var_cvar_df["var_rank"] = range(1, len(var_cvar_df) + 1)

    metrics_df = metrics_df.merge(scorecard_df[["amfi_code", "rank"]], on="amfi_code", how="left")
    metrics_df = metrics_df.sort_values("rank").reset_index(drop=True)

    return metrics_df, scorecard_df, alpha_beta_df, var_cvar_df


def main(out_dir: Path | None = None) -> None:
    """Write the metric CSVs to `out_dir` and print the top five funds."""
    target_dir = Path(out_dir) if out_dir is not None else PROCESSED_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    metrics_df, scorecard_df, alpha_beta_df, var_cvar_df = compute_all_metrics(PROCESSED_DIR)

    metrics_df.to_csv(target_dir / "fund_metrics.csv", index=False)
    scorecard_df.to_csv(target_dir / "fund_scorecard.csv", index=False)
    alpha_beta_df.to_csv(target_dir / "alpha_beta.csv", index=False)
    var_cvar_df.to_csv(target_dir / "var_cvar_report.csv", index=False)

    print("Top 5 Funds by Composite Score:")
    top5 = scorecard_df[["rank", "amfi_code", "scheme_name", "cagr_3yr_pct", "sharpe", "score"]].head(5)
    print(top5.round(2).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compute mutual fund risk and scorecard metrics.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROCESSED_DIR,
        help="Output directory for computed metric CSVs (default: data/processed)",
    )
    args = parser.parse_args()
    main(out_dir=args.out_dir)
