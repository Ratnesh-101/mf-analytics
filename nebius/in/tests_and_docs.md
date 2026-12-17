# Prompt 7: Bonus Test Suite (`tests/test_bonus.py`) & `README.md` Addendum

## Role & Environment
You are a senior Python QA & Technical Documentation Engineer.
- Python 3.13, `pytest`, `pandas` 3.x, `numpy`, `streamlit` 1.68 (`streamlit.testing.v1.AppTest`) available.
- Use `pathlib.Path` only; NO hard-coded absolute paths (`ROOT = Path(__file__).resolve().parent.parent`).
- Use plain `assert` statements (no `unittest.TestCase` subclasses required); runnable BOTH via `python -m pytest -q` AND directly via `python tests/test_bonus.py`.
- Zero network access during tests (mock `fetch_scheme` with `unittest.mock.patch`; test `email_report --send` without env vars).
- Output format: return BOTH outputs in fenced code blocks, each preceded by its exact `FILE:` line:
  1. `FILE: tests/test_bonus.py`
  2. `FILE: docs/README_BONUS_ADDENDUM.md` (the exact "Bonus features" markdown section to append to `README.md`)
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Implement a comprehensive test suite `tests/test_bonus.py` covering all bonus deliverables (Streamlit dashboard, Monte Carlo, Efficient Frontier, Weekly Email Report, Scheduled NAV Refresh), plus a `README.md` addendum documenting how to run each feature.

## Target Modules & Signatures Being Tested
1. `dashboard/streamlit_app.py`:
   - 4 pages selected via `st.sidebar.radio("Navigation", ["Market Overview", "Fund Performance", "Investor Insights", "Risk & Recommender"], key="nav_page")`.
   - Each page has >= 2 interactive filters/slicers.
   - Tested headless via `streamlit.testing.v1.AppTest.from_file(str(ROOT / "dashboard" / "streamlit_app.py"), default_timeout=60)`.
2. `scripts/monte_carlo.py`:
   - `simulate_paths(log_returns: np.ndarray, start_nav: float, years: int = 5, n_paths: int = 10000, method: str = "gbm", seed: int = 42) -> np.ndarray`
   - `compute_percentile_bands(paths: np.ndarray) -> dict[str, np.ndarray]` (keys `"p5"`, `"p25"`, `"p50"`, `"p75"`, `"p95"`).
3. `scripts/efficient_frontier.py`:
   - `select_default_funds(scorecard: pd.DataFrame, master: pd.DataFrame) -> list[int]`
   - `optimize_portfolios(returns: pd.DataFrame, rf: float = 0.065, n_frontier: int = 60, n_random: int = 20000, seed: int = 42) -> dict` (keys `min_var`, `max_sharpe`, `equal_weight` with `weights`, `return`, `volatility`, `sharpe`).
4. `scripts/email_report.py`:
   - `build_email_report(out_path: Path | None = None) -> tuple[str, str, bytes]`
   - `validate_smtp_env(env: dict[str, str] | None = None) -> dict[str, str]`
   - `main(argv: list[str] | None = None) -> int`
5. `scripts/scheduled_nav_refresh.py`:
   - `is_weekday(dt: datetime.date | None = None) -> bool`
   - `append_new_nav_rows(existing_path: Path, fetched_df: pd.DataFrame) -> tuple[pd.DataFrame, int]`
   - `main(argv: list[str] | None = None) -> int`

## Required Test Cases in `tests/test_bonus.py`
Use `tempfile.TemporaryDirectory()` (so tests work identically under both `pytest` and `python tests/test_bonus.py` without needing pytest-specific fixtures).

1. **`test_streamlit_all_pages_and_slicers()`**:
   - Initialize `AppTest.from_file(str(ROOT / "dashboard" / "streamlit_app.py"), default_timeout=60).run()`.
   - Assert `not at.exception`.
   - Iterate through all 4 page names in `["Market Overview", "Fund Performance", "Investor Insights", "Risk & Recommender"]`:
     - Set `at.sidebar.radio(key="nav_page").set_value(page).run()`.
     - Assert `not at.exception`.
     - Verify key widgets exist (e.g., at least 2 interactive filter widgets across `multiselect`, `slider`, `radio`, `selectbox`, `date_input`).
   - On `"Risk & Recommender"`, change the `rec_risk` radio (e.g., to `"High"`) or `rec_top_n` slider and `.run()`, asserting `not at.exception`.
   - On `"Fund Performance"`, change a slicer (e.g. `multiselect`) and `.run()`, asserting `not at.exception`.

2. **`test_monte_carlo_shape_percentiles_and_reproducibility()`**:
   - Generate synthetic daily log-returns (`np.random.default_rng(0).normal(0.0004, 0.01, size=500)`).
   - Run `simulate_paths(r, start_nav=100.0, years=2, n_paths=500, method="gbm", seed=42)` twice -> assert exact equality (`np.array_equal`), assert shape == `(500, 2 * 252 + 1)`, assert all `paths[:, 0] == 100.0`.
   - Compute `bands = compute_percentile_bands(paths)` -> assert `np.all(bands["p5"] <= bands["p25"])`, `p25 <= p50`, `p50 <= p75`, `p75 <= p95`.
   - Also test `method="bootstrap"` returns same shape and positive values.

3. **`test_efficient_frontier_constraints_and_sharpe()`**:
   - Load real `02_nav_history.csv` (`is_filled == 0`), `01_fund_master.csv`, and `fund_scorecard.csv` from `ROOT / "data" / "processed"`.
   - Call `codes = select_default_funds(scorecard, master)` -> assert `len(codes) == 5` and `len(set(codes)) == 5`.
   - Compute daily returns for those 5 codes and call `res = optimize_portfolios(returns, n_frontier=20, n_random=500, seed=42)`.
   - For each of `min_var`, `max_sharpe`, `equal_weight`:
     - Assert `abs(np.sum(w) - 1.0) < 1e-6`.
     - Assert `np.all(w >= -1e-9)`.
   - Assert `res["max_sharpe"]["sharpe"] >= res["equal_weight"]["sharpe"] - 1e-6`.

4. **`test_email_report_html_and_send_refusal()`**:
   - Write HTML to a temp path via `build_email_report(out_path=tmp_html)` -> assert file exists, and HTML contains `"Bluestock"`, `"Risk"`, `"Mirae Asset"`, and `"not investment advice"`.
   - Call `main(["--send", "--out", str(tmp_html)])` with `unittest.mock.patch.dict(os.environ, {}, clear=True)` -> assert return code != 0 (or catches `ValueError`/`SystemExit` non-zero).

5. **`test_scheduled_nav_refresh_weekday_guard_and_incremental_append()`**:
   - Test `is_weekday(datetime.date(2026, 4, 18))` (Saturday) is `False`, `is_weekday(datetime.date(2026, 4, 19))` (Sunday) is `False`, `is_weekday(datetime.date(2026, 4, 20))` (Monday) is `True`.
   - Test `append_new_nav_rows`: create a temp `nav_119018.csv` with 2 dates (`2026-04-15`, `2026-04-16`), pass a mocked `fetched_df` with 3 dates (`2026-04-16`, `2026-04-17`, `2026-04-20`) -> assert `n_new == 2` and combined CSV has 4 unique sorted rows.
   - Test `main(["--raw-dir", str(tmp_raw), "--log-file", str(tmp_log)])` on a mocked Saturday (without `--force`) returns `0` and does NOT call `fetch_scheme`.
   - Test `main(["--force", "--raw-dir", str(tmp_raw), "--log-file", str(tmp_log)])` with mocked `fetch_scheme` returns `0` and creates `live_nav_all.csv`.

6. **`if __name__ == "__main__":` direct runner**:
   - Runs all 5 `test_*` functions, prints `PASS: <name>` for each, and exits `0` on success.

## Required `docs/README_BONUS_ADDENDUM.md` Content
- A clean `## Bonus Features` section ready to append to `README.md`, with exact CLI commands and brief descriptions for:
  - Interactive Streamlit Dashboard (`streamlit run dashboard/streamlit_app.py`)
  - Power BI Build Specification (`dashboard/POWERBI_SPEC.md`)
  - Weekday NAV Refresh Scheduler (`python scripts/scheduled_nav_refresh.py --force --run-etl`, `scripts/schedule/crontab.txt`, `scripts/schedule/register_windows_task.ps1`)
  - Monte Carlo NAV Simulation (`python scripts/monte_carlo.py --method gbm --paths 10000 --years 5`)
  - Markowitz Efficient Frontier (`python scripts/efficient_frontier.py`)
  - Automated Weekly HTML Email Report (`python scripts/email_report.py` and `--send`)
  - Bonus Test Suite (`python -m pytest -q tests/test_bonus.py` or `python tests/test_bonus.py`)

## Acceptance Criteria
1. `python -m pytest -q tests/test_bonus.py` and `python tests/test_bonus.py` both pass all 5 tests in < 120 seconds with zero network calls.
2. `docs/README_BONUS_ADDENDUM.md` documents exact commands matching the implemented scripts.
