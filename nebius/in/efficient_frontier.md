# Prompt 5: Markowitz Efficient Frontier (`scripts/efficient_frontier.py`)

## Role & Environment
You are a senior Quantitative Portfolio Engineer.
- Python 3.13, `pandas` 3.x, `numpy`, `scipy`, `matplotlib` available.
- Use `pathlib.Path` only; NO hard-coded absolute paths (`ROOT = Path(__file__).resolve().parent.parent`).
- Simple, readable code; minimal comments; no network access.
- Output format: return the COMPLETE file in a fenced code block preceded by the exact line:
  `FILE: scripts/efficient_frontier.py`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Implement bonus B4 (`scripts/efficient_frontier.py`): Markowitz Mean-Variance Efficient Frontier for 5 selected mutual funds.
Include a clear module docstring caveat about estimation error and in-sample bias in mean-variance optimization.

## Inputs, Schemas & Sample Rows (`data/processed/`)

1. `01_fund_master.csv` (40 funds; `sub_category` values include `Large Cap`, `Mid Cap`, `Small Cap`, `Flexi Cap`, `Gilt`, `Short Duration`, `Liquid`, etc.; `category` is `Equity` or `Debt`)
   Columns: `amfi_code` (int64), `fund_house` (str), `scheme_name` (str), `category` (str), `sub_category` (str), `plan` (str), `launch_date` (str), `benchmark` (str), `expense_ratio_pct` (float64), `exit_load_pct` (float64), `min_sip_amount` (int64), `min_lumpsum_amount` (int64), `fund_manager` (str), `risk_category` (str), `sebi_category_code` (str)
   Sample rows:
   ```csv
   amfi_code,fund_house,scheme_name,category,sub_category,plan,launch_date,benchmark,expense_ratio_pct,exit_load_pct,min_sip_amount,min_lumpsum_amount,fund_manager,risk_category,sebi_category_code
   119551,SBI Mutual Fund,SBI Bluechip Fund - Regular Plan - Growth,Equity,Large Cap,Regular,2006-02-14,NIFTY 100 TRI,1.54,1.0,500,1000,Sohini Andani,Moderate,EC01
   119552,SBI Mutual Fund,SBI Bluechip Fund - Direct Plan - Growth,Equity,Large Cap,Direct,2013-01-01,NIFTY 100 TRI,0.66,1.0,500,1000,Sohini Andani,Moderate,EC01
   119598,SBI Mutual Fund,SBI Small Cap Fund - Regular Plan - Growth,Equity,Small Cap,Regular,2009-09-09,BSE 250 SmallCap TRI,1.43,1.0,500,1000,R. Srinivasan,Very High,EC03
   ```

2. `fund_scorecard.csv` (40 rows, sorted by `score` descending)
   Columns: `rank` (int64), `amfi_code` (int64), `scheme_name` (str), `fund_house` (str), `category` (str), `cagr_3yr_pct` (float64), `sharpe` (float64), `sortino` (float64), `alpha_annual_pct` (float64), `beta` (float64), `expense_ratio_pct` (float64), `max_drawdown_pct` (float64), `rank_3yr_return`..`score` (float64)
   Sample rows:
   ```csv
   rank,amfi_code,scheme_name,fund_house,category,cagr_3yr_pct,sharpe,sortino,alpha_annual_pct,beta,expense_ratio_pct,max_drawdown_pct,rank_3yr_return,rank_sharpe,rank_alpha,rank_expense,rank_drawdown,score
   1,148567,Mirae Asset Large Cap Fund - Regular - Growth,Mirae Asset MF,Equity,31.495335576695418,1.4482911703262602,2.385644373368819,26.98375144191807,0.023683558075848606,1.46,-11.265729075028275,92.5,100.0,85.0,45.0,82.5,84.75
   2,100033,HDFC Mid-Cap Opportunities Fund - Regular - Growth,HDFC Mutual Fund,Equity,33.75958695571646,1.0936987435346308,1.8291339615146944,27.19535450128533,0.0051035258305283,1.38,-16.217208574644847,97.5,85.0,87.5,60.0,52.5,82.25
   3,120505,ICICI Pru Midcap Fund - Regular - Growth,ICICI Prudential MF,Equity,29.64993404956926,1.1801011976606492,2.0293529404657464,29.26358334175106,0.0005490042506317283,1.36,-18.188513572116292,90.0,90.0,95.0,65.0,40.0,82.25
   ```

3. `02_nav_history.csv` (filter `is_filled == 0`)
   Columns: `amfi_code` (int64), `date` (str), `nav` (float64), `is_filled` (int64)
   Sample rows:
   ```csv
   amfi_code,date,nav,is_filled
   100016,2022-01-03,520.4608,0
   100016,2022-01-04,515.0971,0
   100016,2022-01-05,521.7239,0
   ```

## Mathematical & Implementation Specifications
- Constants: `TRADING_DAYS_PER_YEAR = 252`, `RISK_FREE_RATE = 0.065`.
- **Default 5 Fund Selection** (`select_default_funds(scorecard_df, master_df) -> list[int]`):
  - Merge `fund_scorecard.csv` with `01_fund_master.csv` on `amfi_code` to get `sub_category` and `category`.
  - Pick the highest-scoring (`rank` ascending / `score` descending) fund in each of:
    1. `sub_category == "Large Cap"`
    2. `sub_category == "Mid Cap"`
    3. `sub_category == "Small Cap"`
    4. `sub_category == "Flexi Cap"`
    5. `category == "Debt"` (best Debt fund)
  - Support CLI `--funds` (`nargs="+"`, `type=int`) to override with custom AMFI codes.
- **Returns & Covariance**:
  - Pivot trading-day NAVs (`is_filled == 0`) for the selected `amfi_code`s, compute daily simple returns `.pct_change().dropna()`.
  - Annualized mean return vector: `mu = returns.mean().to_numpy() * 252.0`.
  - Annualized covariance matrix: `cov = returns.cov().to_numpy() * 252.0`.
- **Portfolio Optimization (`scipy.optimize.minimize`, `method="SLSQP"`)**:
  - Long-only bounds: `[(0.0, 1.0)] * n_assets`.
  - Equality constraint: `np.sum(w) - 1.0 == 0`.
  - Portfolio return: `w @ mu`; volatility: `np.sqrt(w @ cov @ w)`; Sharpe: `(ret - RISK_FREE_RATE) / vol`.
  - **Minimum-Variance portfolio**: minimize volatility starting from equal weights `np.full(n, 1.0 / n)`.
  - **Maximum-Sharpe portfolio**: minimize `-sharpe` (with multi-start or clean initial guess `1/n`).
  - **Equal-Weight benchmark**: `w_eq = np.full(n, 1.0 / n)`.
  - **Efficient Frontier**: 60 target returns evenly spaced between `min_var_ret` and `mu.max() * 0.999` (to avoid boundary infeasibility); for each target return `r_target`, minimize volatility subject to `w @ mu == r_target` and `sum(w) == 1`.
  - **Random Portfolios**: `20000` random long-only portfolios (`rng = np.random.default_rng(seed)`, `w = rng.dirichlet(np.ones(n), size=20000)`) computed vectorized (`rets = w @ mu`, `vols = np.sqrt(np.einsum("ij,jk,ik->i", w, cov, w))`, `sharpes = (rets - RISK_FREE_RATE) / vols`).

## Required Function Signatures & CLI
- `select_default_funds(scorecard: pd.DataFrame, master: pd.DataFrame) -> list[int]`
- `optimize_portfolios(returns: pd.DataFrame, rf: float = RISK_FREE_RATE, n_frontier: int = 60, n_random: int = 20000, seed: int = 42) -> dict`
  - Returns dict containing `min_var`, `max_sharpe`, `equal_weight` (each with `weights`, `return`, `volatility`, `sharpe`), `frontier_vols`, `frontier_rets`, `random_vols`, `random_rets`, `random_sharpes`, `mu`, `cov`, `corr`.
- CLI (`argparse`):
  - `--funds`: optional list of `int` AMFI codes.
  - `--seed`: `int`, default `42`.
  - `--random-portfolios`: `int`, default `20000`.

## Outputs
1. `reports/efficient_frontier.png`:
   - Scatter of 20,000 random portfolios coloured by Sharpe ratio (`viridis` or teal/navy gradient) with colorbar.
   - Efficient frontier curve plotted clearly in navy `#1F2A44`.
   - Marked points with readable, non-overlapping annotations for: **Max Sharpe** (star marker), **Min Variance** (diamond marker), **Equal Weight** (square marker), and individual funds.
   - Axis labels: `"Annualized Volatility (%)"`, `"Annualized Expected Return (%)"`, title & caveat subtitle.
2. `data/processed/efficient_frontier_weights.csv`:
   - Rows: `Max Sharpe`, `Min Variance`, `Equal Weight`.
   - Columns: `portfolio`, one weight column per selected fund (`weight_<amfi_code>`), `expected_return_pct`, `volatility_pct`, `sharpe`.
3. Printed output: selected funds mapping, correlation matrix, and portfolio weights/metrics table.

## Acceptance Criteria
1. `python scripts/efficient_frontier.py` runs in < 60 seconds and writes `reports/efficient_frontier.png` and `data/processed/efficient_frontier_weights.csv`.
2. For all 3 saved portfolios (`Max Sharpe`, `Min Variance`, `Equal Weight`), weights are `>= 0` (within `-1e-9`) and sum to `1.0` (within `1e-6`).
3. `Max Sharpe` portfolio Sharpe >= `Equal Weight` portfolio Sharpe.
