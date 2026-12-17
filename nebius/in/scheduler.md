# Prompt 3: Weekday NAV Refresh Scheduler (`scripts/scheduled_nav_refresh.py` + `scripts/schedule/*`)

## Role & Environment
You are a senior Python Data Engineering & DevOps engineer.
- Python 3.13, `pandas` 3.x, `requests` available.
- Use `pathlib.Path` only; NO hard-coded absolute paths in Python (`ROOT = Path(__file__).resolve().parent.parent`).
- Simple, readable code; minimal comments; no network access during unit tests.
- Output format: return ALL 4 COMPLETE files in fenced code blocks, each preceded by its exact `FILE: <relative path>` line:
  1. `FILE: scripts/scheduled_nav_refresh.py`
  2. `FILE: scripts/schedule/crontab.txt`
  3. `FILE: scripts/schedule/register_windows_task.ps1`
  4. `FILE: scripts/schedule/README.md`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Implement bonus B1: "schedule ETL as a cron job auto-fetching NAV from mfapi.in every weekday at 8 PM".

## Existing Code to Reuse
1. `scripts/live_nav_fetch.py`:
   - `SCHEMES`: dict mapping 6 AMFI codes (`"119018"`, `"119598"`, `"120586"`, `"118632"`, `"120465"`, `"120152"`) to expected names.
   - `fetch_scheme(code: str) -> pd.DataFrame`: fetches `https://api.mfapi.in/mf/{code}` and returns a DataFrame sorted ascending by `date` with columns `["date", "nav", "scheme_code", "scheme_name", "fund_house"]` where `date` is `datetime64[ns]` and `nav` is `float`.
   - Import `SCHEMES` and `fetch_scheme` from `live_nav_fetch` (adding `ROOT / "scripts"` to `sys.path` if needed).
2. `scripts/etl_pipeline.py`:
   - Invocable via `subprocess.run([sys.executable, str(ROOT / "scripts" / "etl_pipeline.py")], check=True)` or importing `etl_pipeline.main()`.

## Existing Raw NAV CSV Schema & Sample Rows (`data/raw/nav_<code>.csv` & `data/raw/live_nav_all.csv`)
Columns: `date` (yyyy-mm-dd), `nav` (float64), `scheme_code` (int64/str), `scheme_name` (str), `fund_house` (str).
Sample rows from `data/raw/nav_118632.csv`:
```csv
date,nav,scheme_code,scheme_name,fund_house
2013-01-02,14.6967,118632,Nippon India Large Cap Fund - Direct Plan - Growth Option,Nippon India Mutual Fund
2013-01-03,14.7305,118632,Nippon India Large Cap Fund - Direct Plan - Growth Option,Nippon India Mutual Fund
2013-01-04,14.8037,118632,Nippon India Large Cap Fund - Direct Plan - Growth Option,Nippon India Mutual Fund
```

## Detailed Specifications

### 1. `scripts/scheduled_nav_refresh.py`
- **CLI flags (`argparse`)**:
  - `--force`: run even on Saturday/Sunday (bypass weekday guard).
  - `--run-etl`: invoke `scripts/etl_pipeline.py` after a successful (or partial) NAV refresh.
  - `--retries`: int, default `3` (exponential backoff: e.g. `1s, 2s, 4s` between attempts, configurable or short in tests).
  - `--raw-dir`: optional `Path` override (default `ROOT / "data" / "raw"`), helpful for testing without mutating real data.
  - `--log-file`: optional `Path` override (default `ROOT / "logs" / "scheduled_nav_refresh.log"`).
- **Weekday Guard**:
  - Provide a testable function `is_weekday(dt: datetime.date | None = None) -> bool` (returns `True` for Mon–Fri `weekday() < 5`, `False` for Sat/Sun).
  - If not a weekday and `--force` is not set: log info message, print a clear skip message, and exit with code `0`.
- **Incremental Append & Rebuild**:
  - Provide a testable function `append_new_nav_rows(existing_path: Path, fetched_df: pd.DataFrame) -> tuple[pd.DataFrame, int]`:
    - If `existing_path` exists, read it, normalize `date` to `pd.to_datetime(...).dt.strftime("%Y-%m-%d")`, and filter `fetched_df` to rows whose date is strictly NOT already in `existing_path` (or `> max_existing_date` / deduplicated on `date`, keeping new dates sorted ascending).
    - Concatenate, sort by `date` ascending, write back to `existing_path` (`index=False`), and return `(combined_df, n_new_rows)`.
  - Provide `fetch_with_retry(code: str, max_retries: int = 3, base_delay: float = 1.0) -> pd.DataFrame`:
    - Calls `fetch_scheme(code)` with up to `max_retries` attempts and exponential backoff (`base_delay * (2 ** attempt)`). Raises the last exception if all retries fail.
  - Rebuild `raw_dir / "live_nav_all.csv"` by concatenating all `nav_<code>.csv` DataFrames (existing + updated) whenever at least one scheme succeeds.
- **Logging & Output**:
  - Configure `logging.handlers.RotatingFileHandler` writing to `logs/scheduled_nav_refresh.log` (`maxBytes=1_048_576`, `backupCount=5`, UTF-8) plus `StreamHandler`.
  - Print a one-line summary per scheme: e.g. `[{code}] new_rows={n_new} | latest_date={latest_date} | latest_nav={latest_nav:.4f}` (or `[{code}] FAILED: {exc}`).
- **Exit Codes**:
  - `0`: all schemes succeeded (or skipped on weekend without `--force`).
  - `1`: partial failure (some schemes succeeded, some failed).
  - `2`: total failure (all schemes failed, or `--run-etl` failed).
  - Expose `main(argv: list[str] | None = None) -> int` and call `sys.exit(main())` under `if __name__ == "__main__":`.

### 2. `scripts/schedule/crontab.txt`
- Crontab entry for `20:00` Monday–Friday (`0 20 * * 1-5`) with clear absolute-path placeholders (`/path/to/mf-analytics/venv/bin/python /path/to/mf-analytics/scripts/scheduled_nav_refresh.py --run-etl >> /path/to/mf-analytics/logs/cron_nav.log 2>&1`) and inline comments explaining each cron field and how to install (`crontab -e`).

### 3. `scripts/schedule/register_windows_task.ps1`
- PowerShell script using `Register-ScheduledTask` to create a Windows Scheduled Task named `BluestockMF_NavRefresh` running Mon–Fri at `8:00 PM` (`New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 8:00PM`), using `$ProjectRoot\venv\Scripts\python.exe` with argument `scripts\scheduled_nav_refresh.py --run-etl` and `-WorkingDirectory $ProjectRoot`.
- **Safety default**: Must default to dry-run (`[switch]$Register`) so running the script without `-Register` prints the exact command/configuration and does NOT register anything unless `-Register` is explicitly passed.

### 4. `scripts/schedule/README.md`
- Concise setup guide covering Linux/macOS cron (`crontab.txt`), Windows Task Scheduler (`register_windows_task.ps1`), manual `--force` and `--run-etl` usage, log file location (`logs/scheduled_nav_refresh.log`), and exit codes (`0`, `1`, `2`).

## Acceptance Criteria
1. All 4 files exist at the exact paths.
2. `scripts/scheduled_nav_refresh.py` passes unit tests with mocked `fetch_scheme` (no network access): weekday guard skips Sat/Sun unless `--force`, incremental append adds only new dates and updates `live_nav_all.csv`, retries 3 times on transient errors, returns exit codes 0/1/2 appropriately.
3. Execution time < 60 seconds.
