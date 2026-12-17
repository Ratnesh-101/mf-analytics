# Prompt 4: Monte Carlo NAV Simulation (`scripts/monte_carlo.py`)

## Role & Environment
You are a senior Quantitative Finance & Python Engineer.
- Python 3.13, `pandas` 3.x, `numpy`, `matplotlib` available.
- Use `pathlib.Path` only; NO hard-coded absolute paths (`ROOT = Path(__file__).resolve().parent.parent`).
- Vectorized NumPy only (NO per-path Python `for` loops).
- Simple, readable code; minimal comments; no network access.
- Output format: return the COMPLETE file in a fenced code block preceded by the exact line:
  `FILE: scripts/monte_carlo.py`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Implement bonus B3 (`scripts/monte_carlo.py`): Monte Carlo simulation projecting NAV growth over 5 years (default) with uncertainty bands for the top 5 funds by scorecard rank (or custom `--funds`).
Include a clear docstring and plot subtitle caveat: *"Parameters are estimated in-sample from ~4.4 years of historical data; uncertainty bands are illustrative, not forecasts."*

## Inputs, Schemas & Sample Rows (`data/processed/`)

1. `02_nav_history.csv` (filter `is_filled == 0` for trading days)
   Columns: `amfi_code` (int64), `date` (str yyyy-mm-dd), `nav` (float64), `is_filled` (int64)
   Sample rows:
   ```csv
   amfi_code,date,nav,is_filled
   100016,2022-01-03,520.4608,0
   100016,2022-01-04,515.0971,0
   100016,2022-01-05,521.7239,0
   ```

2. `fund_scorecard.csv`
   Columns: `rank` (int64), `amfi_code` (int64), `scheme_name` (str), `fund_house` (str), `category` (str), `cagr_3yr_pct` (float64), `sharpe` (float64), `sortino` (float64), `alpha_annual_pct` (float64), `beta` (float64), `expense_ratio_pct` (float64), `max_drawdown_pct` (float64), `rank_3yr_return`..`score` (float64)
   Sample rows:
   ```csv
   rank,amfi_code,scheme_name,fund_house,category,cagr_3yr_pct,sharpe,sortino,alpha_annual_pct,beta,expense_ratio_pct,max_drawdown_pct,rank_3yr_return,rank_sharpe,rank_alpha,rank_expense,rank_drawdown,score
   1,148567,Mirae Asset Large Cap Fund - Regular - Growth,Mirae Asset MF,Equity,31.495335576695418,1.4482911703262602,2.385644373368819,26.98375144191807,0.023683558075848606,1.46,-11.265729075028275,92.5,100.0,85.0,45.0,82.5,84.75
   2,100033,HDFC Mid-Cap Opportunities Fund - Regular - Growth,HDFC Mutual Fund,Equity,33.75958695571646,1.0936987435346308,1.8291339615146944,27.19535450128533,0.0051035258305283,1.38,-16.217208574644847,97.5,85.0,87.5,60.0,52.5,82.25
   3,120505,ICICI Pru Midcap Fund - Regular - Growth,ICICI Prudential MF,Equity,29.64993404956926,1.1801011976606492,2.0293529404657464,29.26358334175106,0.0005490042506317283,1.36,-18.188513572116292,90.0,90.0,95.0,65.0,40.0,82.25
   ```

## Mathematical & Implementation Specifications
- Constants: `TRADING_DAYS_PER_YEAR = 252`, `RISK_FREE_RATE = 0.065`.
- Daily log-returns from trading days (`is_filled == 0`): $r_t = \ln(\text{NAV}_t / \text{NAV}_{t-1})$.
- Let `n_steps = years * 252`, `start_nav = float(nav_series.iloc[-1])`.
- Use `rng = np.random.default_rng(seed)` (for reproducibility; derive per-fund seed or pass `rng` consistently).
- **Method `"gbm"`** (Geometric Brownian Motion):
  - Estimate daily log-return mean $\mu = \text{mean}(r_t)$ and std $\sigma = \text{std}(r_t, \text{ddof}=1)$ (since $r_t$ are log-returns, $\mu_{\text{step}} = \mu$, or if using arithmetic drift $\mu - 0.5\sigma^2$; log-return mean already includes the $-0.5\sigma^2$ Ito term, so `step_log_returns = rng.normal(loc=mu, scale=sigma, size=(n_paths, n_steps))`).
  - Cumulative log-returns: `cum_log = np.cumsum(step_log_returns, axis=1)`.
  - Simulated paths (including day 0): `paths = start_nav * np.exp(np.hstack([np.zeros((n_paths, 1)), cum_log]))` (shape `(n_paths, n_steps + 1)`).
- **Method `"bootstrap"`**:
  - Resample historical daily log-returns with replacement: `sampled = rng.choice(log_returns, size=(n_paths, n_steps), replace=True)`.
  - `paths = start_nav * np.exp(np.hstack([np.zeros((n_paths, 1)), np.cumsum(sampled, axis=1)]))`.
- **Percentile bands**:
  - Compute `np.percentile(paths, [5, 25, 50, 75, 95], axis=0)` -> shape `(5, n_steps + 1)` where `p5 <= p25 <= p50 <= p75 <= p95` at every time step.
- **Summary metrics per fund** (from terminal column `terminal = paths[:, -1]`):
  - `expected_annual_return_pct`: `((np.mean(terminal) / start_nav) ** (1.0 / years) - 1.0) * 100.0`
  - `prob_loss_pct`: `float(np.mean(terminal < start_nav) * 100.0)`
  - `prob_beat_rf_pct`: `float(np.mean(terminal > start_nav * ((1.0 + RISK_FREE_RATE) ** years)) * 100.0)`

## Required Function Signatures & CLI
- `simulate_paths(log_returns: np.ndarray, start_nav: float, years: int = 5, n_paths: int = 10000, method: str = "gbm", seed: int = 42) -> np.ndarray`
  - Validates `method in {"gbm", "bootstrap"}`, `years > 0`, `n_paths > 0`. Returns `paths` of shape `(n_paths, years * 252 + 1)`.
- `compute_percentile_bands(paths: np.ndarray) -> dict[str, np.ndarray]`
  - Returns keys `"p5"`, `"p25"`, `"p50"`, `"p75"`, `"p95"`, each 1D array of length `paths.shape[1]`.
- `run_simulation(...)` -> runs for selected funds, saves outputs, prints summary table, returns `summary_df`.
- CLI (`argparse`):
  - `--funds`: optional list of `int` AMFI codes (default: top 5 from `fund_scorecard.csv` sorted by `rank`).
  - `--paths`: `int`, default `10000`.
  - `--years`: `int`, default `5`.
  - `--seed`: `int`, default `42`.
  - `--method`: `choices=["gbm", "bootstrap"]`, default `"gbm"`.

## Outputs
1. `reports/monte_carlo_<amfi_code>.png` for each simulated fund:
   - Fan chart showing historical NAV (navy `#1F2A44`), projected median `p50` (teal `#1B9AAA`), shaded `25–75%` and `5–95%` bands, y-axis label `"NAV (INR)"`, title with scheme name & method, subtitle with the in-sample caveat.
2. `reports/monte_carlo_top5_comparison.png`:
   - Side-by-side or normalized (base=100) median + 5–95% band comparison of the simulated funds over the projection horizon, with caveat subtitle.
3. `data/processed/monte_carlo_summary.csv`:
   - Exact columns: `amfi_code, scheme_name, method, start_nav, p5, p25, p50, p75, p95, expected_annual_return_pct, prob_loss_pct, prob_beat_rf_pct`.
4. Printed summary table to stdout via `to_string(index=False)`.

## Acceptance Criteria
1. `python scripts/monte_carlo.py` completes in < 60 seconds and produces `data/processed/monte_carlo_summary.csv`, `reports/monte_carlo_top5_comparison.png`, and 5 `reports/monte_carlo_<amfi_code>.png` files.
2. `simulate_paths` is vectorized (no per-path loops), reproducible for a fixed `seed`, and `p5 <= p25 <= p50 <= p75 <= p95` holds at all steps.
3. Both `--method gbm` and `--method bootstrap` work cleanly.
