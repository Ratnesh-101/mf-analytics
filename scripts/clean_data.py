"""Clean the raw CSVs into data/processed and write reports/cleaning_log.md."""

from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"

RAW_FILES = [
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


def strip_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with surrounding whitespace removed from text values."""
    df = df.copy()
    text_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in text_cols:
        df[col] = df[col].apply(lambda v: v.strip() if isinstance(v, str) else v)
    return df


def format_null_summary(df: pd.DataFrame) -> str:
    """Describe per-column null counts, or 'none'."""
    nulls = df.isna().sum()
    non_zero = nulls[nulls > 0]
    if non_zero.empty:
        return "none"
    return ", ".join(f"{col}: {int(cnt)}" for col, cnt in non_zero.items())


def parse_date_col(series: pd.Series, dayfirst_fallback: bool = False) -> tuple[pd.Series, int]:
    """Parse ISO dates (optionally retrying day-first); return the dates and the invalid count."""
    parsed = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    if dayfirst_fallback:
        mask = parsed.isna() & series.notna()
        if mask.any():
            parsed.loc[mask] = pd.to_datetime(series.loc[mask], dayfirst=True, errors="coerce")
    invalid_count = int((parsed.isna() & series.notna()).sum())
    return parsed, invalid_count


def parse_month_col(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse month values to month-start timestamps; return them and the invalid count."""
    s = series.astype(str).str.strip()
    parsed = pd.to_datetime(s, format="%Y-%m", errors="coerce")
    mask = parsed.isna() & series.notna()
    if mask.any():
        parsed.loc[mask] = pd.to_datetime(series.loc[mask], errors="coerce")
    parsed = parsed.dt.to_period("M").dt.to_timestamp()
    invalid_count = int((parsed.isna() & series.notna()).sum())
    return parsed, invalid_count


def clean_generic(df: pd.DataFrame, logs: list[str]) -> pd.DataFrame:
    """Strip text and drop exact duplicate rows, logging both the count and initial nulls."""
    df = strip_text_columns(df)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    dupes = before - len(df)
    logs.append(f"- Dropped exact duplicate rows: {dupes}")
    logs.append(f"- Nulls before file-specific rules: {format_null_summary(df)}")
    return df


def clean_01_fund_master(df: pd.DataFrame, logs: list[str]) -> pd.DataFrame:
    """Validate launch dates, expense ratios and AMFI codes; keep one row per code."""
    df["launch_date"], invalid_dates = parse_date_col(df["launch_date"])
    if invalid_dates:
        logs.append(f"- Invalid launch_date values coerced to NaT: {invalid_dates}")
    df["launch_date"] = df["launch_date"].dt.strftime("%Y-%m-%d")

    df["expense_ratio_pct"] = pd.to_numeric(df["expense_ratio_pct"], errors="coerce")
    out_of_range = df["expense_ratio_pct"].notna() & (
        (df["expense_ratio_pct"] < 0.1) | (df["expense_ratio_pct"] > 2.5)
    )
    logs.append(f"- expense_ratio_pct outside 0.1..2.5: {int(out_of_range.sum())}")

    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
    invalid_amfi = int(df["amfi_code"].isna().sum())
    if invalid_amfi:
        df = df.dropna(subset=["amfi_code"])
        logs.append(f"- Dropped rows with invalid amfi_code: {invalid_amfi}")
    df["amfi_code"] = df["amfi_code"].astype(int)

    before_unique = len(df)
    df = df.drop_duplicates(subset=["amfi_code"], keep="first").reset_index(drop=True)
    logs.append(f"- Duplicate amfi_code rows dropped: {before_unique - len(df)}")
    return df


def clean_02_nav_history(df: pd.DataFrame, logs: list[str]) -> pd.DataFrame:
    """Validate NAV rows and forward-fill each scheme onto a calendar-day grid with an is_filled flag."""
    original_rows = len(df)
    df["date"], invalid_dates = parse_date_col(df["date"])
    if invalid_dates or df["date"].isna().any():
        bad = int(df["date"].isna().sum())
        df = df.dropna(subset=["date"])
        logs.append(f"- Dropped rows with invalid date: {bad}")

    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    bad_numeric = int((df["amfi_code"].isna() | df["nav"].isna()).sum())
    if bad_numeric:
        df = df.dropna(subset=["amfi_code", "nav"])
        logs.append(f"- Dropped rows with non-numeric amfi_code/nav: {bad_numeric}")

    df["amfi_code"] = df["amfi_code"].astype(int)
    df = df.sort_values(["amfi_code", "date"]).reset_index(drop=True)

    before_dupe = len(df)
    df = df.drop_duplicates(subset=["amfi_code", "date"], keep="last").reset_index(drop=True)
    logs.append(f"- Duplicate (amfi_code, date) dropped (kept last): {before_dupe - len(df)}")

    non_positive = df["nav"] <= 0
    non_positive_count = int(non_positive.sum())
    if non_positive_count:
        df = df.loc[~non_positive].copy()
    logs.append(f"- Rows with nav <= 0 dropped: {non_positive_count}")

    bounds = df.groupby("amfi_code")["date"].agg(min_date="min", max_date="max").reset_index()
    grid = pd.concat(
        [
            pd.DataFrame(
                {
                    "amfi_code": r.amfi_code,
                    "date": pd.date_range(r.min_date, r.max_date, freq="D"),
                }
            )
            for r in bounds.itertuples(index=False)
        ],
        ignore_index=True,
    )
    merged = grid.merge(df, on=["amfi_code", "date"], how="left")
    merged["is_filled"] = merged["nav"].isna().astype(int)
    merged = merged.sort_values(["amfi_code", "date"]).reset_index(drop=True)
    merged["nav"] = merged.groupby("amfi_code")["nav"].ffill()
    merged["date"] = merged["date"].dt.strftime("%Y-%m-%d")

    filled_rows = int(merged["is_filled"].sum())
    final_rows = len(merged)
    logs.append(
        f"- Calendar forward-fill summary: original={original_rows}, filled={filled_rows}, final={final_rows}"
    )
    return merged[["amfi_code", "date", "nav", "is_filled"]]


def clean_07_scheme_performance(df: pd.DataFrame, logs: list[str]) -> pd.DataFrame:
    """Coerce numeric columns and record out-of-range values as anomaly flags without dropping rows."""
    numeric_cols = [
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
    ]
    coerced_nulls: list[str] = []
    for col in numeric_cols:
        before_na = df[col].isna()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        became_null = int((~before_na & df[col].isna()).sum())
        if became_null > 0:
            coerced_nulls.append(f"{col}: {became_null}")
    logs.append(
        f"- Values coerced to null by pd.to_numeric: {', '.join(coerced_nulls) if coerced_nulls else 'none'}"
    )

    df["amfi_code"] = df["amfi_code"].astype(int)

    flags = {
        "expense_ratio_out_of_range": df["expense_ratio_pct"].notna()
        & ((df["expense_ratio_pct"] < 0.1) | (df["expense_ratio_pct"] > 2.5)),
        "return_1yr_out_of_range": df["return_1yr_pct"].notna()
        & ((df["return_1yr_pct"] < -100) | (df["return_1yr_pct"] > 100)),
        "return_3yr_out_of_range": df["return_3yr_pct"].notna()
        & ((df["return_3yr_pct"] < -100) | (df["return_3yr_pct"] > 100)),
        "return_5yr_out_of_range": df["return_5yr_pct"].notna()
        & ((df["return_5yr_pct"] < -100) | (df["return_5yr_pct"] > 100)),
        "beta_out_of_range": df["beta"].notna() & ((df["beta"] < 0) | (df["beta"] > 2)),
        "negative_sharpe": df["sharpe_ratio"].notna() & (df["sharpe_ratio"] < 0),
        "positive_max_drawdown": df["max_drawdown_pct"].notna() & (df["max_drawdown_pct"] > 0),
        "rating_out_of_range": df["morningstar_rating"].notna()
        & ((df["morningstar_rating"] < 1) | (df["morningstar_rating"] > 5)),
    }

    df["expense_ratio_flag"] = flags["expense_ratio_out_of_range"].astype(int)

    flag_lists = [[] for _ in range(len(df))]
    for name, mask in flags.items():
        cnt = int(mask.sum())
        logs.append(f"- Flag {name}: {cnt} (0 is valid)")
        for idx in df.index[mask]:
            flag_lists[idx].append(name)

    df["anomaly_flags"] = [";".join(items) for items in flag_lists]
    return df


def clean_08_investor_transactions(
    df: pd.DataFrame, valid_amfi_codes: set[int], logs: list[str]
) -> pd.DataFrame:
    """Normalise transaction type and KYC values and drop invalid or orphan transactions."""
    tx_map = {
        "sip": "SIP",
        "systematic investment plan": "SIP",
        "lump sum": "Lumpsum",
        "lumpsum": "Lumpsum",
        "lump-sum": "Lumpsum",
        "redeem": "Redemption",
        "redemption": "Redemption",
    }
    raw_tx = df["transaction_type"].astype(str).str.strip().str.lower()
    mapped_tx = raw_tx.map(tx_map)
    unmapped_mask = mapped_tx.isna()
    if unmapped_mask.any():
        bad_vals = df.loc[unmapped_mask, "transaction_type"].value_counts().to_dict()
        logs.append(f"- Dropped unmapped transaction_type rows ({int(unmapped_mask.sum())}): {bad_vals}")
        df = df.loc[~unmapped_mask].copy()
        mapped_tx = mapped_tx.loc[~unmapped_mask]
    else:
        logs.append("- Unmapped transaction_type values: 0")
    df["transaction_type"] = mapped_tx

    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    bad_amount = df["amount_inr"].isna() | (df["amount_inr"] <= 0)
    bad_amount_count = int(bad_amount.sum())
    if bad_amount_count:
        df = df.loc[~bad_amount].copy()
    logs.append(f"- Dropped rows with non-numeric or <= 0 amount_inr: {bad_amount_count}")

    df["transaction_date"], invalid_dates = parse_date_col(
        df["transaction_date"], dayfirst_fallback=True
    )
    if invalid_dates or df["transaction_date"].isna().any():
        bad_dt = int(df["transaction_date"].isna().sum())
        df = df.dropna(subset=["transaction_date"]).copy()
        logs.append(f"- Dropped rows with unparseable transaction_date: {bad_dt}")
    else:
        logs.append("- Unparseable transaction_date rows: 0")
    df["transaction_date"] = df["transaction_date"].dt.strftime("%Y-%m-%d")

    kyc_norm = df["kyc_status"].astype(str).str.strip().str.title()
    valid_kyc = kyc_norm.isin(["Verified", "Pending"])
    invalid_kyc_count = int((~valid_kyc).sum())
    if invalid_kyc_count:
        df = df.loc[valid_kyc].copy()
        kyc_norm = kyc_norm.loc[valid_kyc]
    df["kyc_status"] = kyc_norm
    logs.append(f"- Invalid kyc_status rows dropped: {invalid_kyc_count}")

    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce")
    bad_amfi = df["amfi_code"].isna()
    if bad_amfi.any():
        df = df.loc[~bad_amfi].copy()
    df["amfi_code"] = df["amfi_code"].astype(int)

    orphan_mask = ~df["amfi_code"].isin(valid_amfi_codes)
    orphan_count = int(orphan_mask.sum())
    if orphan_count:
        df = df.loc[~orphan_mask].copy()
    logs.append(f"- Orphan amfi_code rows not in fund_master dropped: {orphan_count}")

    return df.reset_index(drop=True)


def clean_other_file(filename: str, df: pd.DataFrame, logs: list[str]) -> pd.DataFrame:
    """Apply date, month, positive-value and weight checks to the remaining files."""
    if "date" in df.columns:
        df["date"], invalid = parse_date_col(df["date"])
        if invalid:
            df = df.dropna(subset=["date"]).copy()
            logs.append(f"- Dropped rows with invalid date: {invalid}")
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")

    if "portfolio_date" in df.columns:
        df["portfolio_date"], invalid = parse_date_col(df["portfolio_date"])
        if invalid:
            df = df.dropna(subset=["portfolio_date"]).copy()
            logs.append(f"- Dropped rows with invalid portfolio_date: {invalid}")
        df["portfolio_date"] = df["portfolio_date"].dt.strftime("%Y-%m-%d")

    if "month" in df.columns:
        df["month"], invalid = parse_month_col(df["month"])
        if invalid:
            df = df.dropna(subset=["month"]).copy()
            logs.append(f"- Dropped rows with invalid month: {invalid}")
        df["month"] = df["month"].dt.strftime("%Y-%m-%d")

    positive_cols = [
        c
        for c in df.columns
        if (
            (c.endswith("_crore") and c != "net_inflow_crore")
            or c in {"close_value", "market_value_cr", "current_price_inr"}
        )
    ]
    for col in positive_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        bad = df[col].isna() | (df[col] <= 0)
        bad_cnt = int(bad.sum())
        if bad_cnt:
            df = df.loc[~bad].copy()
        logs.append(f"- {col} <= 0 or non-numeric dropped: {bad_cnt}")

    if "net_inflow_crore" in df.columns:
        df["net_inflow_crore"] = pd.to_numeric(df["net_inflow_crore"], errors="coerce")
        non_pos = int((df["net_inflow_crore"] <= 0).sum())
        logs.append(f"- net_inflow_crore <= 0 (net outflows kept): {non_pos}")

    if "weight_pct" in df.columns:
        df["weight_pct"] = pd.to_numeric(df["weight_pct"], errors="coerce")
        bad_w = df["weight_pct"].isna() | (df["weight_pct"] < 0) | (df["weight_pct"] > 100)
        bad_w_cnt = int(bad_w.sum())
        if bad_w_cnt:
            df = df.loc[~bad_w].copy()
        logs.append(f"- weight_pct outside 0..100 dropped: {bad_w_cnt}")

    return df.reset_index(drop=True)


def main() -> None:
    """Clean every raw file, write the processed CSVs and the cleaning log."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    log_lines = ["# Data Cleaning Log", ""]
    valid_amfi_codes: set[int] = set()

    for filename in RAW_FILES:
        raw_path = RAW_DIR / filename
        out_path = PROCESSED_DIR / filename
        df = pd.read_csv(raw_path)
        before_rows = len(df)

        file_logs = [f"## {filename}", f"- Raw rows: {before_rows}"]
        df = clean_generic(df, file_logs)

        if filename == "01_fund_master.csv":
            df = clean_01_fund_master(df, file_logs)
            valid_amfi_codes = set(df["amfi_code"].tolist())
        elif filename == "02_nav_history.csv":
            df = clean_02_nav_history(df, file_logs)
        elif filename == "07_scheme_performance.csv":
            df = clean_07_scheme_performance(df, file_logs)
        elif filename == "08_investor_transactions.csv":
            df = clean_08_investor_transactions(df, valid_amfi_codes, file_logs)
        else:
            df = clean_other_file(filename, df, file_logs)

        after_rows = len(df)
        file_logs.append(f"- Cleaned rows: {after_rows}")
        file_logs.append(f"- Nulls after cleaning: {format_null_summary(df)}")
        file_logs.append("")

        df.to_csv(out_path, index=False)
        print(f"{filename}: {before_rows} -> {after_rows}")
        log_lines.extend(file_logs)

    (REPORTS_DIR / "cleaning_log.md").write_text("\n".join(log_lines), encoding="utf-8")


if __name__ == "__main__":
    main()
