"""End-to-end ETL orchestrator: check, optional live fetch, quality, clean, load, metrics."""

import argparse
import contextlib
import importlib
import importlib.util
import io
import logging
import sqlite3
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
RAW_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "data" / "db" / "bluestock_mf.db"
LOGS_DIR = BASE_DIR / "logs"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

ALL_STEPS = ["check", "live", "quality", "clean", "load", "metrics"]
EXPECTED_RAW_FILES = [
    "01_fund_master.csv",
    "02_nav_history.csv",
    "03_aum_by_fund_house.csv",
    "04_monthly_sip_inflows.csv",
    "05_category_inflows.csv",
    "06_industry_folio_count.csv",
    "07_scheme_performance.csv",
    "08_investor_transactions.csv",
    "09_portfolio_holdings.csv",
    "10_benchmark_indices.csv",
]
EXPECTED_DB_TABLES = [
    "dim_fund",
    "dim_date",
    "fact_nav",
    "fact_transactions",
    "fact_performance",
    "fact_aum",
    "fact_sip_inflows",
    "fact_category_inflows",
    "fact_industry_folios",
    "fact_holdings",
    "fact_benchmark",
]


REQUIRED_PACKAGES = ["numpy", "pandas", "scipy"]


class StepFilter(logging.Filter):
    """Give every log record a `step` field so the formatter never fails."""
    def filter(self, record: logging.LogRecord) -> bool:
        """Default `step` to 'pipeline' and keep the record."""
        if not hasattr(record, "step"):
            record.step = "pipeline"
        return True


def setup_logger() -> logging.Logger:
    """Return the pipeline logger writing to stderr and logs/etl.log."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("etl_pipeline")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(step)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    step_filter = StepFilter()

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(step_filter)

    file_handler = logging.FileHandler(LOGS_DIR / "etl.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(step_filter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    return logger


def step_check_raw() -> None:
    """Raise if a required package or expected raw CSV is missing."""
    absent = [name for name in REQUIRED_PACKAGES if importlib.util.find_spec(name) is None]
    if absent:
        raise ModuleNotFoundError(
            f"Missing Python packages: {', '.join(absent)}. Run: pip install -r requirements.txt"
        )
    missing = [name for name in EXPECTED_RAW_FILES if not (RAW_DIR / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing expected raw files in {RAW_DIR}: {', '.join(missing)}")


def verify_sqlite_tables(logger: logging.Logger) -> None:
    """Log row counts and raise if the database is missing or any expected table is empty."""
    if not DB_PATH.is_file():
        raise FileNotFoundError(f"SQLite database not found at {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    try:
        empty_tables = []
        for table in EXPECTED_DB_TABLES:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            logger.info("Table %-22s -> %d rows", table, count, extra={"step": "load"})
            if count <= 0:
                empty_tables.append(table)
        if empty_tables:
            raise RuntimeError(f"Empty SQLite tables detected: {', '.join(empty_tables)}")
    finally:
        conn.close()


def call_module_main(module_name: str, quiet: bool):
    """Import a sibling script and run its main(), optionally hiding its stdout."""
    mod = importlib.import_module(module_name)
    if quiet:
        with contextlib.redirect_stdout(io.StringIO()):
            return mod.main()
    return mod.main()


def parse_steps(steps_arg: str | None, include_live: bool) -> list[str]:
    """Turn the --steps and --live arguments into an ordered, validated list of step names."""
    if steps_arg is None:
        return ALL_STEPS if include_live else [s for s in ALL_STEPS if s != "live"]

    requested = [s.strip().lower() for s in steps_arg.split(",") if s.strip()]
    invalid = [s for s in requested if s not in ALL_STEPS]
    if invalid:
        raise ValueError(f"Invalid step(s): {', '.join(invalid)}. Choose from: {', '.join(ALL_STEPS)}")
    if not requested:
        raise ValueError("No valid steps specified in --steps.")

    if include_live and "live" not in requested:
        idx = 1 if "check" in requested else 0
        requested.insert(idx, "live")
    return requested


def run_step(step_name: str, quiet: bool, logger: logging.Logger) -> None:
    """Run one named pipeline step, raising on failure."""
    if step_name == "check":
        step_check_raw()
    elif step_name == "live":
        failed = call_module_main("live_nav_fetch", quiet=quiet)
        if failed:
            raise RuntimeError(f"live NAV fetch failed for scheme codes: {failed}")
    elif step_name == "quality":
        call_module_main("data_ingestion", quiet=quiet)
    elif step_name == "clean":
        call_module_main("clean_data", quiet=quiet)
    elif step_name == "load":
        call_module_main("load_db", quiet=quiet)
        verify_sqlite_tables(logger)
    elif step_name == "metrics":
        call_module_main("compute_metrics", quiet=quiet)
    else:
        raise ValueError(f"Unknown step: {step_name}")


def main() -> int:
    """Run the selected steps, print a summary and return the process exit code."""
    parser = argparse.ArgumentParser(description="Run the Bluestock MF Analytics ETL pipeline.")
    parser.add_argument("--live", action="store_true", help="Include optional live NAV refresh step.")
    parser.add_argument(
        "--steps",
        type=str,
        default=None,
        help="Comma-separated steps to run: check,live,quality,clean,load,metrics",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress stdout from called scripts while keeping logger output.",
    )
    args = parser.parse_args()

    logger = setup_logger()
    try:
        steps_to_run = parse_steps(args.steps, args.live)
    except ValueError as exc:
        logger.error("%s", exc, extra={"step": "pipeline"})
        return 1

    logger.info("Starting ETL pipeline with steps: %s", ", ".join(steps_to_run), extra={"step": "pipeline"})
    results: list[tuple[str, str, float]] = []
    pipeline_failed = False

    for step in steps_to_run:
        t0 = time.perf_counter()
        logger.info("Starting step '%s'", step, extra={"step": step})
        try:
            run_step(step, quiet=args.quiet, logger=logger)
            elapsed = time.perf_counter() - t0
            results.append((step, "PASS", elapsed))
            logger.info("Completed step '%s' in %.2fs", step, elapsed, extra={"step": step})
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            if step == "live":
                results.append((step, "WARN", elapsed))
                logger.warning(
                    "Optional step 'live' failed (%s); continuing pipeline.",
                    exc,
                    extra={"step": step},
                )
            else:
                results.append((step, "FAILED", elapsed))
                logger.exception("Step '%s' failed after %.2fs", step, elapsed, extra={"step": step})
                pipeline_failed = True
                break

    print("\n=== ETL Pipeline Summary ===")
    print(f"{'Step':<12} {'Status':<10} {'Seconds':>10}")
    print("-" * 34)
    for step, status, elapsed in results:
        print(f"{step:<12} {status:<10} {elapsed:>10.2f}")
    overall = "FAIL" if pipeline_failed else "PASS"
    print("-" * 34)
    print(f"Overall: {overall}")

    return 1 if pipeline_failed else 0


if __name__ == "__main__":
    sys.exit(main())
