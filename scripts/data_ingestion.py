from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"

POSITIVE_COLS = [
    "nav",
    "aum_crore",
    "aum_lakh_crore",
    "amount_inr",
    "close_value",
    "market_value_cr",
    "current_price_inr",
]

PCT_BOUNDS = {
    "weight_pct": (0, 100),
    "exit_load_pct": (0, 10),
    "std_dev_ann_pct": (0, 200),
    "max_drawdown_pct": (-100, 100),
}


def load_csvs(raw_dir: Path) -> dict[str, pd.DataFrame]:
    dfs = {}
    for path in sorted(raw_dir.glob("*.csv")):
        if path.name.startswith("nav_") or path.name == "live_nav_all.csv":
            continue
        dfs[path.name] = pd.read_csv(path)
    return dfs


def is_text_col(series: pd.Series) -> bool:
    return series.dtype == object or pd.api.types.is_string_dtype(series)


def check_anomalies(df: pd.DataFrame) -> list[str]:
    anomalies = []
    n_rows = len(df)

    for col in df.columns:
        nulls = int(df[col].isna().sum())
        if nulls > 0:
            pct = (nulls / n_rows * 100) if n_rows else 0.0
            anomalies.append(f"Nulls in '{col}': {nulls} ({pct:.2f}%)")

    dups = int(df.duplicated().sum())
    if dups > 0:
        anomalies.append(f"Duplicate rows: {dups}")

    for col in df.columns:
        if not is_text_col(df[col]):
            continue
        non_null = df[col].dropna()
        if non_null.empty:
            continue

        col_lower = col.lower()
        if "date" in col_lower or col_lower == "month":
            parsed = pd.to_datetime(non_null, errors="coerce")
            ok = int(parsed.notna().sum())
            anomalies.append(
                f"Date-like text column '{col}' (dtype={df[col].dtype}): {ok}/{len(non_null)} parseable as datetime"
            )
            continue

        numeric_ok = pd.to_numeric(non_null, errors="coerce").notna().mean()
        if numeric_ok > 0.90:
            anomalies.append(
                f"Numeric-looking text column '{col}' (dtype={df[col].dtype}): {numeric_ok * 100:.1f}% convertible to numeric"
            )

        str_vals = non_null.astype(str)
        ws_count = int((str_vals != str_vals.str.strip()).sum())
        if ws_count > 0:
            anomalies.append(f"Leading/trailing whitespace in '{col}': {ws_count} rows")
        stripped = str_vals.str.strip()
        if stripped.str.lower().nunique() < stripped.nunique():
            anomalies.append(f"Inconsistent text casing in '{col}'")

    for col in POSITIVE_COLS:
        if col in df.columns:
            vals = pd.to_numeric(df[col], errors="coerce")
            bad = int((vals <= 0).sum())
            if bad > 0:
                anomalies.append(f"Values <= 0 in '{col}': {bad}")

    if "expense_ratio_pct" in df.columns:
        er = pd.to_numeric(df["expense_ratio_pct"], errors="coerce")
        high_er = int((er > 5).sum())
        neg_er = int((er < 0).sum())
        if high_er > 0:
            anomalies.append(f"expense_ratio_pct > 5: {high_er}")
        if neg_er > 0:
            anomalies.append(f"expense_ratio_pct < 0: {neg_er}")

    for col in df.columns:
        if "pct" not in col.lower() or col == "expense_ratio_pct":
            continue
        vals = pd.to_numeric(df[col], errors="coerce")
        low, high = PCT_BOUNDS.get(col, (-100, 1000))
        out_of_range = int(((vals < low) | (vals > high)).sum())
        if out_of_range > 0:
            anomalies.append(f"'{col}' outside [{low}, {high}]: {out_of_range}")

    if "launch_date" in df.columns:
        ld = pd.to_datetime(df["launch_date"], errors="coerce")
        future = int((ld > pd.Timestamp.today()).sum())
        if future > 0:
            anomalies.append(f"launch_date in the future: {future}")

    if "num_schemes" in df.columns:
        ns = pd.to_numeric(df["num_schemes"], errors="coerce")
        neg = int((ns < 0).sum())
        if neg > 0:
            anomalies.append(f"Negative num_schemes: {neg}")

    return anomalies


def normalize_codes(series: pd.Series) -> set[str]:
    return set(
        series.dropna()
        .astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


def main() -> None:
    dfs = load_csvs(RAW_DIR)

    print("=== 1. Files and Column Headers ===")
    for name, df in dfs.items():
        print(f"{name}: {list(df.columns)}")

    print("\n=== 2. Shape, Dtypes, and Head ===")
    for name, df in dfs.items():
        print(f"\n--- {name} ---")
        print(f"Shape: {df.shape}")
        print("Dtypes:")
        print(df.dtypes)
        print("Head:")
        print(df.head())

    print("\n=== 3. Anomalies Per File ===")
    all_anomalies: dict[str, list[str]] = {}
    for name, df in dfs.items():
        anomalies = check_anomalies(df)
        all_anomalies[name] = anomalies
        print(f"\n--- {name} ---")
        if anomalies:
            for item in anomalies:
                print(f"  - {item}")
        else:
            print("  - None")

    print("\n=== 4. Fund Master Value Counts ===")
    fm_df = dfs.get("01_fund_master.csv")
    if fm_df is not None:
        for col in ["fund_house", "category", "sub_category", "risk_category"]:
            if col in fm_df.columns:
                print(f"\n--- {col} ---")
                print(fm_df[col].value_counts(dropna=False))

    print("\n=== 5. AMFI Code Cross-Check ===")
    nav_df = dfs.get("02_nav_history.csv")
    amfi_lines = []
    if fm_df is not None and nav_df is not None:
        fm_codes = normalize_codes(fm_df["amfi_code"])
        nav_codes = normalize_codes(nav_df["amfi_code"])
        missing_in_nav = sorted(fm_codes - nav_codes)
        missing_in_fm = sorted(nav_codes - fm_codes)

        line1 = f"Codes in fund_master missing from nav_history ({len(missing_in_nav)}): {missing_in_nav}"
        line2 = f"Codes in nav_history missing from fund_master ({len(missing_in_fm)}): {missing_in_fm}"
        print(line1)
        print(line2)
        amfi_lines = [line1, line2]
    else:
        msg = "Skipped AMFI check (01_fund_master.csv or 02_nav_history.csv missing)."
        print(msg)
        amfi_lines = [msg]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / "data_quality_summary.md"
    lines = ["# Data Quality Summary\n", "## Files Overview\n"]
    for name, df in dfs.items():
        lines.append(f"- **{name}**: {df.shape[0]} rows, {df.shape[1]} cols")

    lines.append("\n## Anomalies\n")
    for name, anomalies in all_anomalies.items():
        lines.append(f"### {name}")
        if anomalies:
            for item in anomalies:
                lines.append(f"- {item}")
        else:
            lines.append("- None")
        lines.append("")

    lines.append("## AMFI Code Check\n")
    for line in amfi_lines:
        lines.append(f"- {line}")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nReport written to {report_path}")


if __name__ == "__main__":
    main()
