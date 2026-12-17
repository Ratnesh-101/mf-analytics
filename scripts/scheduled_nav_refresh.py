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


def _main(argv: list[str] | None = None) -> int:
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


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    finally:
        for handler in list(LOGGER.handlers):
            LOGGER.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    sys.exit(main())
