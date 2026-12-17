FILE: scripts/scheduled_nav_refresh.py
```python
from __future__ import annotations

import argparse
import datetime
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import subprocess
import sys
import time

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from live_nav_fetch import SCHEMES, fetch_scheme

LOGGER = logging.getLogger("scheduled_nav_refresh")
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_LOG_FILE = ROOT / "logs" / "scheduled_nav_refresh.log"


def is_weekday(dt: datetime.date | None = None) -> bool:
    target = dt if dt is not None else datetime.date.today()
    return target.weekday() < 5


def _normalize_dates(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"]).dt.strftime("%Y-%m-%d")
    return normalized


def append_new_nav_rows(
    existing_path: Path, fetched_df: pd.DataFrame
) -> tuple[pd.DataFrame, int]:
    fetched = _normalize_dates(fetched_df)
    fetched = fetched.drop_duplicates(subset=["date"], keep="last")

    if existing_path.exists():
        existing = _normalize_dates(pd.read_csv(existing_path))
    else:
        existing = fetched.iloc[0:0].copy()

    existing_dates = set(existing["date"])
    new_rows = fetched.loc[~fetched["date"].isin(existing_dates)].copy()
    n_new_rows = len(new_rows)

    combined = pd.concat([existing, new_rows], ignore_index=True)
    combined = (
        combined.sort_values("date", kind="stable")
        .drop_duplicates(subset=["date"], keep="last")
        .reset_index(drop=True)
    )

    existing_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(existing_path, index=False)
    return combined, n_new_rows


def fetch_with_retry(
    code: str, max_retries: int = 3, base_delay: float = 1.0
) -> pd.DataFrame:
    if max_retries < 1:
        raise ValueError("max_retries must be at least 1")

    for attempt in range(max_retries):
        try:
            return fetch_scheme(code)
        except Exception as exc:
            if attempt == max_retries - 1:
                raise
            delay = base_delay * (2**attempt)
            LOGGER.warning(
                "Fetch %s attempt %d/%d failed: %s; retrying in %.2fs",
                code,
                attempt + 1,
                max_retries,
                exc,
                delay,
            )
            time.sleep(delay)

    raise RuntimeError("Retry loop exited unexpectedly")


def _configure_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False

    for handler in list(LOGGER.handlers):
        LOGGER.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    file_handler = RotatingFileHandler(
        str(log_file),
        maxBytes=1_048_576,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    LOGGER.addHandler(file_handler)
    LOGGER.addHandler(stream_handler)


def _report(message: str, level: int = logging.INFO) -> None:
    LOGGER.log(level, "%s", message)
    print(message, flush=True)


def _rebuild_live_nav_all(raw_dir: Path) -> None:
    nav_paths = sorted(raw_dir.glob("nav_*.csv"))
    frames = [_normalize_dates(pd.read_csv(path)) for path in nav_paths]
    if not frames:
        return

    live_nav = pd.concat(frames, ignore_index=True)
    live_nav.to_csv(raw_dir / "live_nav_all.csv", index=False)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Incrementally refresh mutual fund NAV data on weekdays."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Run even when the weekday guard detects Saturday or Sunday.",
    )
    parser.add_argument(
        "--run-etl",
        action="store_true",
        help="Run etl_pipeline.py after a full or partial NAV refresh.",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Maximum fetch attempts per scheme (default: 3).",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=DEFAULT_RAW_DIR,
        help=f"Raw NAV directory (default: {DEFAULT_RAW_DIR}).",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_FILE,
        help=f"Log file path (default: {DEFAULT_LOG_FILE}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    _configure_logging(args.log_file)

    if not args.force and not is_weekday():
        message = (
            "Skipping NAV refresh: the weekday guard detected Saturday/Sunday. "
            "Use --force to run anyway."
        )
        LOGGER.info(message)
        print(message, flush=True)
        return 0

    LOGGER.info(
        "Starting NAV refresh for %d schemes (retries=%d, run_etl=%s)",
        len(SCHEMES),
        args.retries,
        args.run_etl,
    )
    args.raw_dir.mkdir(parents=True, exist_ok=True)

    succeeded = 0
    failed = 0

    for code in SCHEMES:
        try:
            fetched = fetch_with_retry(code, max_retries=args.retries)
            combined, n_new = append_new_nav_rows(
                args.raw_dir / f"nav_{code}.csv", fetched
            )

            if combined.empty:
                summary = f"[{code}] new_rows={n_new} | latest_date=NA | latest_nav=NA"
            else:
                latest = combined.iloc[-1]
                summary = (
                    f"[{code}] new_rows={n_new} | "
                    f"latest_date={latest['date']} | "
                    f"latest_nav={float(latest['nav']):.4f}"
                )
        except Exception as exc:
            failed += 1
            _report(f"[{code}] FAILED: {exc}", logging.ERROR)
            continue

        succeeded += 1
        _report(summary)

    if succeeded:
        try:
            _rebuild_live_nav_all(args.raw_dir)
            LOGGER.info("Rebuilt %s", args.raw_dir / "live_nav_all.csv")
        except Exception as exc:
            LOGGER.error("Failed to rebuild live_nav_all.csv: %s", exc)
            print(f"live_nav_all.csv REBUILD FAILED: {exc}", flush=True)
            return 2

        if args.run_etl:
            try:
                LOGGER.info("Running ETL pipeline")
                subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "etl_pipeline.py")],
                    check=True,
                )
                LOGGER.info("ETL pipeline completed successfully")
            except Exception as exc:
                LOGGER.error("ETL pipeline failed: %s", exc)
                print(f"ETL FAILED: {exc}", flush=True)
                return 2

    if succeeded == 0:
        LOGGER.error("NAV refresh failed for all schemes")
        return 2
    if failed:
        LOGGER.warning(
            "NAV refresh partially completed: %d succeeded, %d failed",
            succeeded,
            failed,
        )
        return 1

    LOGGER.info("NAV refresh completed successfully for all %d schemes", succeeded)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

FILE: scripts/schedule/crontab.txt
```text
# Crontab fields: minute hour day-of-month month day-of-week command
# 0 = minute 00; 20 = 20:00 (8 PM); first * = every day of the month;
# second * = every month; 1-5 = Monday through Friday.
# The schedule uses the machine's local timezone.

# Installation:
# 1. Replace every /path/to/mf-analytics with the project's absolute path.
# 2. Create the logs directory before installing this entry.
# 3. Run `crontab -e`, paste the entry below, save, and verify with `crontab -l`.

0 20 * * 1-5 /path/to/mf-analytics/venv/bin/python /path/to/mf-analytics/scripts/scheduled_nav_refresh.py --run-etl >> /path/to/mf-analytics/logs/cron_nav.log 2>&1
```

FILE: scripts/schedule/register_windows_task.ps1
```powershell
[CmdletBinding()]
param(
    [switch]$Register
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$PythonExe = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$TaskName = "BluestockMF_NavRefresh"
$Arguments = "scripts\scheduled_nav_refresh.py --run-etl"
$Description = "Refresh mutual fund NAV data and run the ETL pipeline on weekdays."

$action = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument $Arguments `
    -WorkingDirectory $ProjectRoot

$trigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday `
    -At 8:00PM

if (-not $Register) {
    Write-Host "DRY RUN: no scheduled task will be created or changed."
    Write-Host ""
    Write-Host "Configuration:"
    Write-Host "  Task name:         $TaskName"
    Write-Host "  Execute:           $PythonExe"
    Write-Host "  Arguments:         $Arguments"
    Write-Host "  Working directory: $ProjectRoot"
    Write-Host "  Schedule:          Monday-Friday at 8:00 PM (local time)"
    Write-Host "  Full command:      `"$PythonExe`" $Arguments"
    Write-Host ""
    Write-Host "Registration command using the action and trigger objects above:"
    Write-Host "  Register-ScheduledTask -TaskName $TaskName -Action `$action -Trigger `$trigger -Description `"$Description`" -Force"
    Write-Host ""
    Write-Host "To apply this configuration, run:"
    Write-Host "  & `"$PSCommandPath`" -Register"
    return
}

if (-not (Test-Path -LiteralPath $PythonExe -PathType Leaf)) {
    throw "Python executable not found: $PythonExe. Create the project venv first."
}

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Description $Description `
    -Force | Out-Null

Write-Host "Registered scheduled task '$TaskName'."
Write-Host "It will run Monday through Friday at 8:00 PM in the current user's context."
```

FILE: scripts/schedule/README.md
```markdown
# Weekday NAV Refresh Scheduler

The scheduler incrementally fetches all configured schemes from mfapi.in, appends only new NAV dates, and rebuilds `data/raw/live_nav_all.csv`. Both schedules run at **8:00 PM local time, Monday through Friday**, and pass `--run-etl` so the ETL pipeline runs after a full or partial refresh.

## Linux/macOS: cron

1. Ensure dependencies are installed in the project's `venv`.
2. From the project root, create the log directory:

   ```sh
   mkdir -p logs
   ```

3. Open `scripts/schedule/crontab.txt` and replace every `/path/to/mf-analytics` placeholder with the project's absolute path.
4. Install the entry:

   ```sh
   crontab -e
   ```

   Paste the uncommented cron entry, save, and verify it with `crontab -l`.

For a one-time manual cron test, run the same Python command directly before waiting for the next scheduled run.

## Windows: Task Scheduler

The PowerShell script creates a task named `BluestockMF_NavRefresh`. It expects the virtual environment at `venv\Scripts\python.exe` and uses the project root as the working directory.

From the project root, inspect the configuration without changing the system:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\schedule\register_windows_task.ps1
```

This dry run is the default. Explicitly pass `-Register` to create or replace the task:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\schedule\register_windows_task.ps1 -Register
```

Registration uses the current user's context and may require appropriate Windows permissions.

## Manual execution and testing

Run during a weekday without ETL:

```sh
python scripts/scheduled_nav_refresh.py
```

Run and then execute the ETL pipeline:

```sh
python scripts/scheduled_nav_refresh.py --run-etl
```

Bypass the Saturday/Sunday guard:

```sh
python scripts/scheduled_nav_refresh.py --force --run-etl
```

The default maximum is three fetch attempts per scheme. Override it, or redirect output data and logs for isolated testing, with:

```sh
python scripts/scheduled_nav_refresh.py --retries 3 --raw-dir /tmp/nav-test/raw --log-file /tmp/nav-test/refresh.log
```

Without `--force`, a Saturday/Sunday invocation performs no fetches and exits successfully.

## Logs

- Scheduler log: `logs/scheduled_nav_refresh.log`
- Rotation: 1,048,576 bytes per file, with five backups
- Cron stdout/stderr log: `logs/cron_nav.log`

Windows Task Scheduler and manual runs write scheduler details to the rotating scheduler log. Cron additionally captures Python and ETL console output in `cron_nav.log`.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every scheme succeeded, or the run was skipped by the weekend guard. |
| `1` | Partial refresh: at least one scheme succeeded and at least one failed; a successful ETL run does not change this status. |
| `2` | Every scheme failed, rebuilding `live_nav_all.csv` failed, or a requested ETL run failed. |
```

Tests can mock `fetch_scheme`, use temporary `--raw-dir`/`--log-file` paths, and call `fetch_with_retry(..., base_delay=0)` to avoid real backoff delays.
