# Prompt 6: Automated Weekly HTML Email Report (`scripts/email_report.py`)

## Role & Environment
You are a senior Python Automation & Reporting Engineer.
- Python 3.13, `pandas` 3.x, `numpy`, `matplotlib` available.
- Use `pathlib.Path` only; NO hard-coded absolute paths (`ROOT = Path(__file__).resolve().parent.parent`).
- Simple, readable code; minimal comments; NO network access in default/dry-run mode.
- Output format: return the COMPLETE file in a fenced code block preceded by the exact line:
  `FILE: scripts/email_report.py`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Implement bonus B5 (`scripts/email_report.py`): automated HTML email report generator creating weekly mutual fund performance summaries (`reports/weekly_email_report.html`) and optionally sending via SMTP STARTTLS.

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

2. `fund_scorecard.csv` (40 rows)
   Columns: `rank` (int64), `amfi_code` (int64), `scheme_name` (str), `fund_house` (str), `category` (str), `cagr_3yr_pct` (float64), `sharpe` (float64), `sortino` (float64), `alpha_annual_pct` (float64), `beta` (float64), `expense_ratio_pct` (float64), `max_drawdown_pct` (float64), `rank_3yr_return`..`score` (float64)
   Sample rows:
   ```csv
   rank,amfi_code,scheme_name,fund_house,category,cagr_3yr_pct,sharpe,sortino,alpha_annual_pct,beta,expense_ratio_pct,max_drawdown_pct,rank_3yr_return,rank_sharpe,rank_alpha,rank_expense,rank_drawdown,score
   1,148567,Mirae Asset Large Cap Fund - Regular - Growth,Mirae Asset MF,Equity,31.495335576695418,1.4482911703262602,2.385644373368819,26.98375144191807,0.023683558075848606,1.46,-11.265729075028275,92.5,100.0,85.0,45.0,82.5,84.75
   2,100033,HDFC Mid-Cap Opportunities Fund - Regular - Growth,HDFC Mutual Fund,Equity,33.75958695571646,1.0936987435346308,1.8291339615146944,27.19535450128533,0.0051035258305283,1.38,-16.217208574644847,97.5,85.0,87.5,60.0,52.5,82.25
   3,120505,ICICI Pru Midcap Fund - Regular - Growth,ICICI Prudential MF,Equity,29.64993404956926,1.1801011976606492,2.0293529404657464,29.26358334175106,0.0005490042506317283,1.36,-18.188513572116292,90.0,90.0,95.0,65.0,40.0,82.25
   ```

3. `var_cvar_report.csv` (40 rows, sorted by `var_95_pct` ascending so `var_rank == 1` is steepest loss)
   Columns: `amfi_code` (int64), `scheme_name` (str), `category` (str), `n_days` (int64), `var_95_pct` (float64), `cvar_95_pct` (float64), `var_99_pct` (float64), `worst_day_pct` (float64), `var_rank` (int64)
   Sample rows:
   ```csv
   amfi_code,scheme_name,category,n_days,var_95_pct,cvar_95_pct,var_99_pct,worst_day_pct,var_rank
   119599,SBI Small Cap Fund - Direct Plan - Growth,Equity,1149,-2.6859,-3.2384,-3.6078,-4.5429,1
   119095,Axis Small Cap Fund - Regular - Growth,Equity,1149,-2.6188,-3.1667,-3.4203,-4.8367,2
   101207,ABSL Small Cap Fund - Regular - Growth,Equity,1149,-2.6021,-3.2459,-3.7071,-5.1847,3
   ```

## HTML Email Design & Content Requirements
- **Layout**: Inline-CSS responsive HTML email using a centered `600px` max-width `<table>` layout safe for Gmail/Outlook/Apple Mail.
- **Colour Palette**: Navy `#1F2A44` header, Teal `#1B9AAA` accents, Light Grey `#F3F5F8` KPI/summary cards, Red `#C0392B` negative values / risk alert.
- **Required Sections**:
  1. **Header**: Title (`Bluestock Mutual Fund Weekly Summary`) and exact date range of the latest week in the data (last 5 trading days of `02_nav_history.csv` `is_filled == 0`, e.g., `start_date` to `end_date`).
  2. **KPI Row**: 3 cards: Tracked Schemes (`40`), Weekly Avg Return (`%`), Top Scorecard Fund (`Mirae Asset Large Cap Fund...`, Score `84.75`).
  3. **Top-5 & Bottom-5 Weekly NAV Movers Table**: Computed from `02_nav_history.csv` (`is_filled == 0`) over the last 5 trading days (`(nav_last / nav_5_ago - 1) * 100`), joined with `fund_scorecard.csv` for `scheme_name` and `category`.
  4. **Embedded Chart**: A clean horizontal bar chart (rendered via `matplotlib` in memory as PNG) showing the Top-5 (teal `#1B9AAA`) and Bottom-5 (red `#C0392B`) weekly movers. Embed as base64 `data:image/png;base64,...` in `reports/weekly_email_report.html` so browser preview works standalone, and when building the MIME email for `--send`, attach the PNG bytes as a `MIMEImage` with `Content-ID: <weekly_movers_chart>` (`cid:weekly_movers_chart`).
  5. **Top 5 Scorecard Funds Table**: `rank`, `scheme_name`, `category`, `cagr_3yr_pct`, `sharpe`, `score`.
  6. **Risk Note**: Highlight the fund with the largest 95% daily VaR loss from `var_cvar_report.csv` (`var_rank == 1`, `SBI Small Cap Fund - Direct Plan - Growth`, `95% VaR: -2.69%`, `95% CVaR: -3.24%`).
  7. **Footer**: Educational disclaimer (`"Educational summary based on historical data; not investment advice."`) and dataset window caveat.

## CLI & SMTP Behavior
- **CLI flags (`argparse`)**:
  - Default (no flags) or `--preview`: builds `reports/weekly_email_report.html`, prints its path, does NOT open a browser and does NOT make any network calls.
  - `--send`: sends the email via `smtplib.SMTP(host, port)` + `starttls()` + `login(user, password)`.
  - `--out`: optional output HTML path (default `ROOT / "reports" / "weekly_email_report.html"`).
- **Environment variables required for `--send`**:
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO` (comma-separated recipients).
  - If `--send` is passed and ANY of these 6 env vars is missing or empty, refuse to send: print a clear error listing the missing variable names and exit with non-zero code (e.g. `1`) or raise `ValueError` inside a helper function `validate_smtp_env()`.
  - **Security**: NEVER print or log `SMTP_PASSWORD`.
- **MIME structure**:
  - `multipart/related` -> `multipart/alternative` (plain-text fallback + HTML with `cid:weekly_movers_chart`) + `MIMEImage` (`weekly_movers_chart`).

## Required Function Signatures
- `compute_weekly_movers(nav_df: pd.DataFrame, scorecard_df: pd.DataFrame, n_days: int = 5) -> tuple[pd.DataFrame, pd.DataFrame, str, str]`
  - Returns `(top5_df, bottom5_df, start_date_str, end_date_str)`.
- `build_email_report(out_path: Path | None = None) -> tuple[str, str, bytes]`
  - Generates HTML, writes to `out_path` (default `reports/weekly_email_report.html`), returns `(html_str, plain_text_str, chart_png_bytes)`.
- `validate_smtp_env(env: dict[str, str] | None = None) -> dict[str, str]`
  - Validates required env vars and raises `ValueError` if any are missing.
- `main(argv: list[str] | None = None) -> int`

## Acceptance Criteria
1. `python scripts/email_report.py` runs in < 60 seconds, writes `reports/weekly_email_report.html`, and makes zero network calls.
2. `reports/weekly_email_report.html` contains the 600px table layout, date range, KPI row, Top-5 & Bottom-5 movers, Top-5 scorecard funds, Risk Note, embedded chart, and disclaimer.
3. `python scripts/email_report.py --send` refuses with non-zero exit when any SMTP/EMAIL env var is missing.
