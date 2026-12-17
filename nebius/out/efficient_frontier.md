FILE: scripts/efficient_frontier.py
```python
"""Markowitz mean-variance efficient frontier for selected mutual funds.

Expected-return and covariance estimates are subject to substantial estimation
error, and optimized portfolios can be extreme and sensitive to small input
changes. The resulting frontier and performance metrics are in-sample and
optimistically biased; they do not represent achievable out-of-sample results.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
TRADING_DAYS_PER_YEAR = 252
RISK_FREE_RATE = 0.065
NAVY = "#1F2A44"


def select_default_funds(
    scorecard: pd.DataFrame, master: pd.DataFrame
) -> list[int]:
    metadata = master[["amfi_code", "sub_category", "category"]].rename(
        columns={"category": "master_category"}
    )
    ranked = scorecard.merge(metadata, on="amfi_code", how="left").sort_values(
        ["rank", "score"], ascending=[True, False], kind="stable"
    )
    selectors = [
        ("sub_category", "Large Cap"),
        ("sub_category", "Mid Cap"),
        ("sub_category", "Small Cap"),
        ("sub_category", "Flexi Cap"),
        ("master_category", "Debt"),
    ]
    selected = []
    for column, value in selectors:
        matches = ranked.loc[ranked[column] == value]
        if matches.empty:
            raise ValueError(f"No scored fund found for {column} == {value!r}")
        selected.append(int(matches.iloc[0]["amfi_code"]))
    return selected


def _load_returns(fund_codes: list[int]) -> pd.DataFrame:
    nav = pd.read_csv(
        PROCESSED_DIR / "02_nav_history.csv",
        usecols=["amfi_code", "date", "nav", "is_filled"],
    )
    nav = nav.loc[
        (nav["is_filled"] == 0) & nav["amfi_code"].isin(fund_codes)
    ].copy()
    missing = sorted(set(fund_codes) - set(nav["amfi_code"].unique()))
    if missing:
        raise ValueError(f"No observed NAV history for AMFI codes: {missing}")

    nav["date"] = pd.to_datetime(nav["date"])
    prices = nav.pivot(index="date", columns="amfi_code", values="nav")
    prices = prices.sort_index().reindex(columns=fund_codes)
    returns = prices.pct_change(fill_method=None).dropna()
    if len(returns) < 2:
        raise ValueError("At least two aligned daily returns are required")
    return returns


def _volatility(weights: np.ndarray, cov: np.ndarray) -> float:
    variance = float(weights @ cov @ weights)
    return float(np.sqrt(max(variance, 0.0)))


def _make_portfolio(
    weights: np.ndarray, mu: np.ndarray, cov: np.ndarray, rf: float
) -> dict:
    weights = np.clip(np.asarray(weights, dtype=float), 0.0, 1.0)
    total = float(weights.sum())
    if total <= 0.0:
        raise ValueError("Portfolio weights have no positive mass")
    weights = weights / total

    portfolio_return = float(weights @ mu)
    volatility = _volatility(weights, cov)
    sharpe = (
        float((portfolio_return - rf) / volatility)
        if volatility > 1e-12
        else float("-inf")
    )
    return {
        "weights": weights,
        "return": portfolio_return,
        "volatility": volatility,
        "sharpe": sharpe,
    }


def optimize_portfolios(
    returns: pd.DataFrame,
    rf: float = RISK_FREE_RATE,
    n_frontier: int = 60,
    n_random: int = 20000,
    seed: int = 42,
) -> dict:
    if returns.shape[1] < 2:
        raise ValueError("At least two assets are required")
    if n_frontier < 2:
        raise ValueError("n_frontier must be at least 2")
    if n_random < 1:
        raise ValueError("n_random must be positive")

    mu = returns.mean().to_numpy(dtype=float) * TRADING_DAYS_PER_YEAR
    cov = returns.cov().to_numpy(dtype=float) * TRADING_DAYS_PER_YEAR
    corr = returns.corr()

    n_assets = len(mu)
    equal_weights = np.full(n_assets, 1.0 / n_assets)
    bounds = [(0.0, 1.0)] * n_assets
    sum_constraint = {
        "type": "eq",
        "fun": lambda weights: float(np.sum(weights) - 1.0),
    }
    options = {"maxiter": 500, "ftol": 1e-11, "disp": False}

    min_var_result = minimize(
        lambda weights: _volatility(weights, cov),
        equal_weights,
        method="SLSQP",
        bounds=bounds,
        constraints=[sum_constraint],
        options=options,
    )
    if not min_var_result.success:
        raise RuntimeError(
            f"Minimum-variance optimization failed: {min_var_result.message}"
        )
    min_var = _make_portfolio(min_var_result.x, mu, cov, rf)
    equal_weight = _make_portfolio(equal_weights, mu, cov, rf)

    def negative_sharpe(weights: np.ndarray) -> float:
        volatility = _volatility(weights, cov)
        if volatility <= 1e-12:
            return 1e6
        return -float((weights @ mu - rf) / volatility)

    sharpe_candidates = [equal_weight]
    for start in (equal_weights, min_var["weights"]):
        result = minimize(
            negative_sharpe,
            start,
            method="SLSQP",
            bounds=bounds,
            constraints=[sum_constraint],
            options=options,
        )
        if result.success:
            sharpe_candidates.append(_make_portfolio(result.x, mu, cov, rf))
    max_sharpe = max(sharpe_candidates, key=lambda item: item["sharpe"])

    frontier_vols = []
    frontier_rets = []
    max_asset_weights = np.eye(n_assets)[int(np.argmax(mu))]
    upper_return = float(mu.max() * 0.999)
    targets = np.linspace(min_var["return"], upper_return, n_frontier)
    return_span = float(mu.max() - min_var["return"])
    previous_weights = min_var["weights"]

    for target in targets:
        if return_span > 1e-12:
            alpha = float(
                np.clip(
                    (target - min_var["return"]) / return_span, 0.0, 1.0
                )
            )
            start = (
                (1.0 - alpha) * min_var["weights"]
                + alpha * max_asset_weights
            )
        else:
            start = previous_weights

        constraints = [
            sum_constraint,
            {
                "type": "eq",
                "fun": lambda weights, target=target: float(
                    weights @ mu - target
                ),
            },
        ]
        result = minimize(
            lambda weights: _volatility(weights, cov),
            start,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options=options,
        )
        if not result.success:
            result = minimize(
                lambda weights: _volatility(weights, cov),
                previous_weights,
                method="SLSQP",
                bounds=bounds,
                constraints=constraints,
                options=options,
            )
        if not result.success:
            raise RuntimeError(
                f"Frontier optimization failed at target {target:.6f}: "
                f"{result.message}"
            )

        point = _make_portfolio(result.x, mu, cov, rf)
        frontier_vols.append(point["volatility"])
        frontier_rets.append(point["return"])
        previous_weights = point["weights"]

    rng = np.random.default_rng(seed)
    random_weights = rng.dirichlet(np.ones(n_assets), size=n_random)
    random_rets = random_weights @ mu
    random_variances = np.einsum(
        "ij,jk,ik->i", random_weights, cov, random_weights
    )
    random_vols = np.sqrt(np.maximum(random_variances, 0.0))
    random_sharpes = np.divide(
        random_rets - rf,
        random_vols,
        out=np.full(n_random, np.nan),
        where=random_vols > 1e-12,
    )

    return {
        "min_var": min_var,
        "max_sharpe": max_sharpe,
        "equal_weight": equal_weight,
        "frontier_vols": np.asarray(frontier_vols),
        "frontier_rets": np.asarray(frontier_rets),
        "random_vols": random_vols,
        "random_rets": random_rets,
        "random_sharpes": random_sharpes,
        "mu": mu,
        "cov": cov,
        "corr": corr,
    }


def _annotate_without_overlap(fig, ax, items) -> None:
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    placed_boxes = []
    offsets = [
        (12, 12, "left", "bottom"),
        (12, -12, "left", "top"),
        (-12, 12, "right", "bottom"),
        (-12, -12, "right", "top"),
        (28, 0, "left", "center"),
        (-28, 0, "right", "center"),
        (0, 26, "center", "bottom"),
        (0, -26, "center", "top"),
        (42, 30, "left", "bottom"),
        (-42, 30, "right", "bottom"),
        (42, -30, "left", "top"),
        (-42, -30, "right", "top"),
    ]
    special_labels = {"Max Sharpe", "Min Variance", "Equal Weight"}

    for x, y, text in items:
        artist = None
        box = None
        for dx, dy, horizontal, vertical in offsets:
            if artist is not None:
                artist.remove()
            artist = ax.annotate(
                text,
                xy=(x, y),
                xytext=(dx, dy),
                textcoords="offset points",
                ha=horizontal,
                va=vertical,
                fontsize=8.5,
                fontweight="bold" if text in special_labels else "normal",
                color=NAVY,
                bbox={
                    "boxstyle": "round,pad=0.2",
                    "facecolor": "white",
                    "edgecolor": "none",
                    "alpha": 0.88,
                },
                annotation_clip=False,
                zorder=8,
            )
            box = artist.get_window_extent(renderer=renderer).expanded(
                1.08, 1.18
            )
            if not any(box.overlaps(other) for other in placed_boxes):
                break
        placed_boxes.append(box)


def _save_plot(
    results: dict, fund_codes: list[int], output_path: Path
) -> None:
    fig, ax = plt.subplots(figsize=(13, 8))
    random_scatter = ax.scatter(
        results["random_vols"] * 100.0,
        results["random_rets"] * 100.0,
        c=results["random_sharpes"],
        cmap="viridis",
        s=9,
        alpha=0.5,
        linewidths=0,
        rasterized=True,
    )
    fig.colorbar(random_scatter, ax=ax, pad=0.02, label="Sharpe Ratio")

    ax.plot(
        results["frontier_vols"] * 100.0,
        results["frontier_rets"] * 100.0,
        color=NAVY,
        linewidth=2.6,
        label="Efficient Frontier",
        zorder=4,
    )

    annotations = []
    styles = [
        ("Max Sharpe", "max_sharpe", "*", "#F2B134", 260),
        ("Min Variance", "min_var", "D", "#00A6A6", 90),
        ("Equal Weight", "equal_weight", "s", "#F4F1DE", 85),
    ]
    for label, key, marker, color, size in styles:
        portfolio = results[key]
        x = portfolio["volatility"] * 100.0
        y = portfolio["return"] * 100.0
        ax.scatter(
            [x],
            [y],
            marker=marker,
            s=size,
            color=color,
            edgecolors=NAVY,
            linewidths=0.9,
            label=label,
            zorder=6,
        )
        annotations.append((x, y, label))

    fund_vols = np.sqrt(np.maximum(np.diag(results["cov"]), 0.0)) * 100.0
    fund_rets = results["mu"] * 100.0
    ax.scatter(
        fund_vols,
        fund_rets,
        marker="o",
        s=70,
        color="#C8553D",
        edgecolors="white",
        linewidths=0.8,
        label="Individual Funds (AMFI codes)",
        zorder=5,
    )
    annotations.extend(
        (float(vol), float(ret), str(code))
        for code, vol, ret in zip(fund_codes, fund_vols, fund_rets)
    )

    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("Annualized Expected Return (%)")
    ax.grid(True, alpha=0.2)
    ax.legend(loc="best", fontsize=9, framealpha=0.94)
    ax.margins(x=0.05, y=0.09)
    fig.suptitle(
        "Markowitz Efficient Frontier — Selected Mutual Funds",
        fontsize=16,
        fontweight="bold",
        color=NAVY,
        y=0.985,
    )
    ax.set_title(
        "In-sample estimates: optimization is sensitive to estimation error "
        "and may overstate out-of-sample performance.",
        fontsize=10,
        color="#555555",
        pad=12,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
    _annotate_without_overlap(fig, ax, annotations)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Construct an in-sample Markowitz efficient frontier."
    )
    parser.add_argument(
        "--funds",
        nargs="+",
        type=int,
        default=None,
        help="AMFI codes overriding the default five-fund selection",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--random-portfolios", type=int, default=20000)
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    master = pd.read_csv(PROCESSED_DIR / "01_fund_master.csv")
    scorecard = pd.read_csv(PROCESSED_DIR / "fund_scorecard.csv")
    fund_codes = (
        list(args.funds)
        if args.funds is not None
        else select_default_funds(scorecard, master)
    )
    if len(fund_codes) < 2:
        raise ValueError("Select at least two AMFI codes")
    if len(set(fund_codes)) != len(fund_codes):
        raise ValueError("AMFI codes must be unique")

    master_details = master.drop_duplicates("amfi_code").set_index("amfi_code")
    scorecard_names = scorecard.drop_duplicates("amfi_code").set_index(
        "amfi_code"
    )["scheme_name"]
    print("Selected funds:")
    for code in fund_codes:
        if code in master_details.index:
            details = master_details.loc[code]
            print(
                f"  {code}: {details['scheme_name']} "
                f"[{details['sub_category']}]"
            )
        else:
            name = scorecard_names.get(code, "Unknown scheme")
            print(f"  {code}: {name}")

    returns = _load_returns(fund_codes)
    results = optimize_portfolios(
        returns,
        n_random=args.random_portfolios,
        seed=args.seed,
    )

    print("\nCorrelation matrix:")
    print(results["corr"].round(4).to_string())

    rows = []
    portfolio_names = [
        ("Max Sharpe", "max_sharpe"),
        ("Min Variance", "min_var"),
        ("Equal Weight", "equal_weight"),
    ]
    for label, key in portfolio_names:
        portfolio = results[key]
        row = {"portfolio": label}
        row.update(
            {
                f"weight_{code}": float(weight)
                for code, weight in zip(fund_codes, portfolio["weights"])
            }
        )
        row.update(
            {
                "expected_return_pct": portfolio["return"] * 100.0,
                "volatility_pct": portfolio["volatility"] * 100.0,
                "sharpe": portfolio["sharpe"],
            }
        )
        rows.append(row)

    weights_df = pd.DataFrame(rows)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    weights_path = PROCESSED_DIR / "efficient_frontier_weights.csv"
    plot_path = REPORTS_DIR / "efficient_frontier.png"
    weights_df.to_csv(weights_path, index=False)
    _save_plot(results, fund_codes, plot_path)

    printable = weights_df.copy()
    weight_columns = [f"weight_{code}" for code in fund_codes]
    for column in weight_columns:
        printable[column] = printable[column].map("{:.4f}".format)
    for column in ["expected_return_pct", "volatility_pct"]:
        printable[column] = printable[column].map("{:.2f}".format)
    printable["sharpe"] = printable["sharpe"].map("{:.3f}".format)
    print("\nPortfolio weights and metrics (returns/volatility in %):")
    print(printable.to_string(index=False))
    print(f"\nSaved plot: {plot_path}")
    print(f"Saved weights: {weights_path}")


if __name__ == "__main__":
    main()
```
Run with `python scripts/efficient_frontier.py`; optionally override funds, seed, or random-portfolio count via the CLI flags.
The script writes both requested artifacts and prints the selected-fund mapping, correlation matrix, and portfolio summary.
