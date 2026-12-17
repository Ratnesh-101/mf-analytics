FILE: scripts/monte_carlo.py
```python
"""Monte Carlo NAV projections using GBM or historical bootstrap simulation.

The script simulates the top five funds by scorecard rank, or funds selected
with --funds, and writes fan charts, a normalized comparison chart, and a
terminal-NAV summary. Model parameters are estimated from observed trading-day
NAV history; the resulting uncertainty bands are illustrative, not forecasts.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"

TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.065
CAVEAT = (
    "Parameters are estimated in-sample from ~4.4 years of historical data; "
    "uncertainty bands are illustrative, not forecasts."
)
SUMMARY_COLUMNS = [
    "amfi_code",
    "scheme_name",
    "method",
    "start_nav",
    "p5",
    "p25",
    "p50",
    "p75",
    "p95",
    "expected_annual_return_pct",
    "prob_loss_pct",
    "prob_beat_rf_pct",
]


def simulate_paths(
    log_returns: np.ndarray,
    start_nav: float,
    years: int = 5,
    n_paths: int = 10000,
    method: str = "gbm",
    seed: int = 42,
) -> np.ndarray:
    """Simulate NAV paths, including the starting NAV at time step zero."""
    if method not in {"gbm", "bootstrap"}:
        raise ValueError("method must be 'gbm' or 'bootstrap'")
    if years <= 0:
        raise ValueError("years must be positive")
    if n_paths <= 0:
        raise ValueError("n_paths must be positive")
    if not np.isfinite(start_nav) or start_nav <= 0:
        raise ValueError("start_nav must be finite and positive")

    returns = np.asarray(log_returns, dtype=np.float64).ravel()
    if returns.size == 0:
        raise ValueError("log_returns must not be empty")
    if not np.all(np.isfinite(returns)):
        raise ValueError("log_returns must contain only finite values")
    if method == "gbm" and returns.size < 2:
        raise ValueError("GBM requires at least two historical log returns")

    n_steps = years * TRADING_DAYS_PER_YEAR
    rng = np.random.default_rng(seed)

    if method == "gbm":
        mu = float(np.mean(returns))
        sigma = float(np.std(returns, ddof=1))
        steps = rng.normal(
            loc=mu,
            scale=sigma,
            size=(n_paths, n_steps),
        )
    else:
        steps = rng.choice(
            returns,
            size=(n_paths, n_steps),
            replace=True,
        )

    np.cumsum(steps, axis=1, out=steps)
    np.exp(steps, out=steps)

    paths = np.empty((n_paths, n_steps + 1), dtype=np.float64)
    paths[:, 0] = start_nav
    paths[:, 1:] = steps
    paths[:, 1:] *= start_nav
    return paths


def compute_percentile_bands(paths: np.ndarray) -> dict[str, np.ndarray]:
    """Return the 5th, 25th, 50th, 75th, and 95th NAV percentiles."""
    values = np.percentile(paths, [5, 25, 50, 75, 95], axis=0)
    return {
        "p5": values[0],
        "p25": values[1],
        "p50": values[2],
        "p75": values[3],
        "p95": values[4],
    }


def _add_titles(ax, title: str) -> None:
    ax.set_title(title, fontsize=13, pad=42)
    ax.text(
        0.5,
        1.015,
        CAVEAT,
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=9,
        color="#4A4A4A",
    )


def _plot_fan_chart(
    history: pd.DataFrame,
    bands: dict[str, np.ndarray],
    scheme_name: str,
    method: str,
    output_path: Path,
) -> None:
    last_date = pd.Timestamp(history["date"].iloc[-1])
    n_steps = bands["p50"].size - 1
    future_dates = pd.bdate_range(
        last_date + pd.Timedelta(days=1),
        periods=n_steps,
    )
    projection_dates = pd.DatetimeIndex([last_date]).append(future_dates)

    fig, ax = plt.subplots(figsize=(12, 7))
    ax.plot(
        history["date"],
        history["nav"],
        color="#1F2A44",
        linewidth=1.4,
        label="Historical NAV",
    )
    ax.fill_between(
        projection_dates,
        bands["p5"],
        bands["p95"],
        color="#1B9AAA",
        alpha=0.12,
        label="5–95% band",
    )
    ax.fill_between(
        projection_dates,
        bands["p25"],
        bands["p75"],
        color="#1B9AAA",
        alpha=0.28,
        label="25–75% band",
    )
    ax.plot(
        projection_dates,
        bands["p50"],
        color="#1B9AAA",
        linewidth=2.0,
        label="Projected median",
    )
    ax.set_xlabel("Date")
    ax.set_ylabel("NAV (INR)")
    ax.grid(alpha=0.2)
    ax.legend(loc="best")
    _add_titles(
        ax,
        f"{scheme_name}\nMonte Carlo NAV Projection ({method.upper()})",
    )
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def _plot_comparison(
    comparison: list[tuple[int, str, float, dict[str, np.ndarray]]],
    method: str,
    output_path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(12, 7))

    for index, (code, scheme_name, start_nav, bands) in enumerate(comparison):
        color = f"C{index % 10}"
        horizon = np.arange(bands["p50"].size) / TRADING_DAYS_PER_YEAR
        scale = 100.0 / start_nav
        short_name = (
            scheme_name
            if len(scheme_name) <= 42
            else f"{scheme_name[:39]}..."
        )
        ax.fill_between(
            horizon,
            bands["p5"] * scale,
            bands["p95"] * scale,
            color=color,
            alpha=0.09,
        )
        ax.plot(
            horizon,
            bands["p50"] * scale,
            color=color,
            linewidth=1.8,
            label=f"{code}: {short_name}",
        )

    ax.axhline(100.0, color="#666666", linewidth=0.8, linestyle="--")
    ax.set_xlabel("Projection horizon (years)")
    ax.set_ylabel("Normalized NAV (base = 100)")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8, loc="best")
    _add_titles(
        ax,
        f"Monte Carlo Fund Comparison ({method.upper()}): "
        "Median and 5–95% Band",
    )
    fig.tight_layout()
    fig.savefig(output_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def _select_funds(
    scorecard: pd.DataFrame,
    funds: list[int] | None,
) -> pd.DataFrame:
    ranked = scorecard.sort_values("rank").drop_duplicates("amfi_code")

    if funds is None:
        selected = ranked.head(5).copy()
    else:
        requested = list(dict.fromkeys(int(code) for code in funds))
        by_code = ranked.set_index("amfi_code")
        missing = [code for code in requested if code not in by_code.index]
        if missing:
            raise ValueError(f"AMFI codes not found in scorecard: {missing}")
        selected = by_code.loc[requested].reset_index()

    if selected.empty:
        raise ValueError("No funds selected for simulation")
    return selected


def run_simulation(
    funds: list[int] | None = None,
    n_paths: int = 10000,
    years: int = 5,
    seed: int = 42,
    method: str = "gbm",
) -> pd.DataFrame:
    """Simulate selected funds, save all outputs, and return the summary."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    scorecard = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv")
    selected = _select_funds(scorecard, funds)

    nav_history = pd.read_csv(PROCESSED_DIR / "02_nav_history.csv")
    nav_history = nav_history.loc[
        nav_history["is_filled"] == 0,
        ["amfi_code", "date", "nav"],
    ].copy()
    nav_history["date"] = pd.to_datetime(nav_history["date"])

    summary_rows = []
    comparison = []

    for _, fund in selected.iterrows():
        code = int(fund["amfi_code"])
        scheme_name = str(fund["scheme_name"])
        history = nav_history.loc[
            nav_history["amfi_code"] == code
        ].sort_values("date")

        if len(history) < 2:
            raise ValueError(f"Insufficient trading-day NAV history for {code}")

        nav_values = history["nav"].to_numpy(dtype=np.float64)
        if not np.all(np.isfinite(nav_values)) or np.any(nav_values <= 0):
            raise ValueError(f"NAV history must be finite and positive for {code}")

        log_returns = np.diff(np.log(nav_values))
        start_nav = float(nav_values[-1])
        paths = simulate_paths(
            log_returns=log_returns,
            start_nav=start_nav,
            years=years,
            n_paths=n_paths,
            method=method,
            seed=seed + code,
        )
        bands = compute_percentile_bands(paths)
        terminal = paths[:, -1]
        mean_terminal = float(np.mean(terminal))

        summary_rows.append(
            {
                "amfi_code": code,
                "scheme_name": scheme_name,
                "method": method,
                "start_nav": start_nav,
                "p5": float(bands["p5"][-1]),
                "p25": float(bands["p25"][-1]),
                "p50": float(bands["p50"][-1]),
                "p75": float(bands["p75"][-1]),
                "p95": float(bands["p95"][-1]),
                "expected_annual_return_pct": (
                    (mean_terminal / start_nav) ** (1.0 / years) - 1.0
                )
                * 100.0,
                "prob_loss_pct": float(
                    np.mean(terminal < start_nav) * 100.0
                ),
                "prob_beat_rf_pct": float(
                    np.mean(
                        terminal
                        > start_nav * ((1.0 + RISK_FREE_RATE) ** years)
                    )
                    * 100.0
                ),
            }
        )

        _plot_fan_chart(
            history=history,
            bands=bands,
            scheme_name=scheme_name,
            method=method,
            output_path=REPORTS_DIR / f"monte_carlo_{code}.png",
        )
        comparison.append((code, scheme_name, start_nav, bands))
        del terminal, paths

    _plot_comparison(
        comparison=comparison,
        method=method,
        output_path=REPORTS_DIR / "monte_carlo_top5_comparison.png",
    )

    summary_df = pd.DataFrame(summary_rows, columns=SUMMARY_COLUMNS)
    summary_df.to_csv(
        PROCESSED_DIR / "monte_carlo_summary.csv",
        index=False,
    )
    print(summary_df.to_string(index=False))
    return summary_df


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulate five-year Monte Carlo NAV projections."
    )
    parser.add_argument(
        "--funds",
        type=int,
        nargs="+",
        default=None,
        help="AMFI codes; defaults to the top five scorecard funds.",
    )
    parser.add_argument("--paths", type=int, default=10000)
    parser.add_argument("--years", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--method",
        choices=["gbm", "bootstrap"],
        default="gbm",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_simulation(
        funds=args.funds,
        n_paths=args.paths,
        years=args.years,
        seed=args.seed,
        method=args.method,
    )


if __name__ == "__main__":
    main()
```
Notes: Per-fund seeds use `seed + amfi_code`, making results reproducible and independent of fund selection order. Use `--funds`, `--paths`, `--years`, `--seed`, and `--method` to override the defaults.
