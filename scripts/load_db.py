import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

try:
    from sqlalchemy import create_engine, event
except ImportError:  # optional: pandas can write through the built-in sqlite3 module
    create_engine = event = None

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
DB_PATH = BASE_DIR / "data" / "db" / "bluestock_mf.db"


def to_date_key(series: pd.Series) -> pd.Series:
    dt = pd.to_datetime(series)
    return dt.dt.strftime("%Y%m%d").astype(int)


def build_dim_date(date_series_list: list[pd.Series]) -> pd.DataFrame:
    all_dates = pd.concat([pd.to_datetime(s) for s in date_series_list], ignore_index=True).dropna()
    date_range = pd.date_range(all_dates.min(), all_dates.max(), freq="D")
    return pd.DataFrame(
        {
            "date_key": date_range.strftime("%Y%m%d").astype(int),
            "full_date": date_range.strftime("%Y-%m-%d"),
            "year": date_range.year,
            "quarter": date_range.quarter,
            "month": date_range.month,
            "month_name": date_range.strftime("%B"),
            "year_month": date_range.strftime("%Y-%m"),
            "day": date_range.day,
            "day_of_week": date_range.day_of_week,
            "day_name": date_range.strftime("%A"),
            "is_weekend": (date_range.day_of_week >= 5).astype(int),
        }
    )


def daily_return_pct(df_nav: pd.DataFrame) -> pd.Series:
    """Trading-day return in percent per fund; null on forward-filled days and first NAV."""
    trading = df_nav[df_nav["is_filled"] == 0].sort_values(["amfi_code", "date"])
    returns = trading.groupby("amfi_code")["nav"].pct_change() * 100.0
    return returns.reindex(df_nav.index)


def write_tables(conn: sqlite3.Connection, table_loads: list) -> None:
    """Append every frame to its table, using SQLAlchemy when it is installed."""
    if create_engine is None:
        print("SQLAlchemy not installed; loading with the built-in sqlite3 driver.")
        for table_name, df, _ in table_loads:
            df.to_sql(table_name, conn, if_exists="append", index=False, chunksize=5000)
        conn.commit()
        return

    engine = create_engine(f"sqlite:///{DB_PATH}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    try:
        for table_name, df, _ in table_loads:
            df.to_sql(table_name, engine, if_exists="append", index=False, chunksize=5000)
    finally:
        engine.dispose()


def verify_load(conn: sqlite3.Connection, table_loads: list) -> None:
    """Compare row counts and foreign keys; raise if the database does not match."""
    print("Verification:")
    mismatched = []
    for table_name, df, raw_filename in table_loads:
        db_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        raw_count = len(pd.read_csv(RAW_DIR / raw_filename)) if raw_filename else "N/A"
        status = "PASS" if db_count == len(df) else "FAIL"
        if status == "FAIL":
            mismatched.append(table_name)
        note = " (larger than raw due to calendar forward-fill)" if table_name == "fact_nav" else ""
        print(f"{table_name}: db={db_count}, cleaned={len(df)}, raw={raw_count} -> {status}{note}")

    fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    print(f"PRAGMA foreign_key_check violations: {len(fk_violations)}")
    if mismatched:
        raise RuntimeError(f"Row count mismatch in: {', '.join(mismatched)}")
    if fk_violations:
        raise RuntimeError(f"Foreign key violations, first rows: {fk_violations[:5]}")


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.executescript(schema_sql)

    df_fund = pd.read_csv(PROCESSED_DIR / "01_fund_master.csv")
    df_nav = pd.read_csv(PROCESSED_DIR / "02_nav_history.csv")
    df_aum = pd.read_csv(PROCESSED_DIR / "03_aum_by_fund_house.csv")
    df_sip = pd.read_csv(PROCESSED_DIR / "04_monthly_sip_inflows.csv")
    df_cat = pd.read_csv(PROCESSED_DIR / "05_category_inflows.csv")
    df_folios = pd.read_csv(PROCESSED_DIR / "06_industry_folio_count.csv")
    df_perf = pd.read_csv(PROCESSED_DIR / "07_scheme_performance.csv")
    df_tx = pd.read_csv(PROCESSED_DIR / "08_investor_transactions.csv")
    df_holdings = pd.read_csv(PROCESSED_DIR / "09_portfolio_holdings.csv")
    df_bench = pd.read_csv(PROCESSED_DIR / "10_benchmark_indices.csv")

    dim_date = build_dim_date(
        [
            df_nav["date"],
            df_aum["date"],
            df_sip["month"],
            df_cat["month"],
            df_folios["month"],
            df_tx["transaction_date"],
            df_holdings["portfolio_date"],
            df_bench["date"],
        ]
    )

    df_nav_load = pd.DataFrame(
        {
            "amfi_code": df_nav["amfi_code"],
            "date_key": to_date_key(df_nav["date"]),
            "nav": df_nav["nav"],
            "is_filled": df_nav["is_filled"],
            "daily_return_pct": daily_return_pct(df_nav),
        }
    )

    df_tx_load = df_tx.copy()
    df_tx_load["date_key"] = to_date_key(df_tx_load.pop("transaction_date"))
    df_tx_load = df_tx_load[
        [
            "investor_id",
            "amfi_code",
            "date_key",
            "transaction_type",
            "amount_inr",
            "state",
            "city",
            "city_tier",
            "age_group",
            "gender",
            "annual_income_lakh",
            "payment_mode",
            "kyc_status",
        ]
    ]

    df_perf_load = df_perf[
        [
            "amfi_code",
            "return_1yr_pct",
            "return_3yr_pct",
            "return_5yr_pct",
            "benchmark_3yr_pct",
            "alpha",
            "beta",
            "sharpe_ratio",
            "sortino_ratio",
            "std_dev_ann_pct",
            "max_drawdown_pct",
            "aum_crore",
            "expense_ratio_pct",
            "morningstar_rating",
            "risk_grade",
            "expense_ratio_flag",
            "anomaly_flags",
        ]
    ]

    df_aum_load = pd.DataFrame(
        {
            "fund_house": df_aum["fund_house"],
            "date_key": to_date_key(df_aum["date"]),
            "aum_lakh_crore": df_aum["aum_lakh_crore"],
            "aum_crore": df_aum["aum_crore"],
            "num_schemes": df_aum["num_schemes"],
        }
    )

    df_sip_load = pd.DataFrame(
        {
            "date_key": to_date_key(df_sip["month"]),
            "sip_inflow_crore": df_sip["sip_inflow_crore"],
            "active_sip_accounts_crore": df_sip["active_sip_accounts_crore"],
            "new_sip_accounts_lakh": df_sip["new_sip_accounts_lakh"],
            "sip_aum_lakh_crore": df_sip["sip_aum_lakh_crore"],
            "yoy_growth_pct": df_sip["yoy_growth_pct"],
        }
    )

    df_cat_load = pd.DataFrame(
        {
            "date_key": to_date_key(df_cat["month"]),
            "category": df_cat["category"],
            "net_inflow_crore": df_cat["net_inflow_crore"],
        }
    )

    df_folios_load = pd.DataFrame(
        {
            "date_key": to_date_key(df_folios["month"]),
            "total_folios_crore": df_folios["total_folios_crore"],
            "equity_folios_crore": df_folios["equity_folios_crore"],
            "debt_folios_crore": df_folios["debt_folios_crore"],
            "hybrid_folios_crore": df_folios["hybrid_folios_crore"],
            "others_folios_crore": df_folios["others_folios_crore"],
        }
    )

    df_holdings_load = pd.DataFrame(
        {
            "amfi_code": df_holdings["amfi_code"],
            "stock_symbol": df_holdings["stock_symbol"],
            "stock_name": df_holdings["stock_name"],
            "sector": df_holdings["sector"],
            "weight_pct": df_holdings["weight_pct"],
            "market_value_cr": df_holdings["market_value_cr"],
            "current_price_inr": df_holdings["current_price_inr"],
            "date_key": to_date_key(df_holdings["portfolio_date"]),
        }
    )

    df_bench_load = pd.DataFrame(
        {
            "index_name": df_bench["index_name"],
            "date_key": to_date_key(df_bench["date"]),
            "close_value": df_bench["close_value"],
        }
    )

    table_loads = [
        ("dim_fund", df_fund, "01_fund_master.csv"),
        ("dim_date", dim_date, None),
        ("fact_nav", df_nav_load, "02_nav_history.csv"),
        ("fact_transactions", df_tx_load, "08_investor_transactions.csv"),
        ("fact_performance", df_perf_load, "07_scheme_performance.csv"),
        ("fact_aum", df_aum_load, "03_aum_by_fund_house.csv"),
        ("fact_sip_inflows", df_sip_load, "04_monthly_sip_inflows.csv"),
        ("fact_category_inflows", df_cat_load, "05_category_inflows.csv"),
        ("fact_industry_folios", df_folios_load, "06_industry_folio_count.csv"),
        ("fact_holdings", df_holdings_load, "09_portfolio_holdings.csv"),
        ("fact_benchmark", df_bench_load, "10_benchmark_indices.csv"),
    ]

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        write_tables(conn, table_loads)
        verify_load(conn, table_loads)


if __name__ == "__main__":
    main()
