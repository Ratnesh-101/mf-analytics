# Mutual Fund Analytics Data Dictionary

## Units & Key Definitions

- **crore**: 10 million INR (10,000,000 INR).
- **lakh crore**: 1 trillion INR (100,000 crore INR).
- **pct columns**: Stored as percentages (e.g., `12.5` means `12.5%`, not `0.125`).
- **SIP**: Systematic Investment Plan — recurring (typically monthly) mutual fund purchase.
- **Lumpsum**: One-time mutual fund purchase.
- **Redemption**: Sale / withdrawal of mutual fund units.
- **T30 / B30**: Top 30 cities / Beyond Top 30 cities as classified by SEBI for mutual fund distribution tracking.
- **NAV**: Net Asset Value per unit of a mutual fund scheme.
- **AUM**: Assets Under Management.
- **Alpha**: Excess return of a scheme relative to its benchmark index.
- **Beta**: Sensitivity of a scheme's returns relative to market/benchmark movements.
- **Sharpe Ratio**: Risk-adjusted return per unit of total volatility (standard deviation).
- **Sortino Ratio**: Risk-adjusted return per unit of downside volatility.
- **Max Drawdown**: Maximum peak-to-trough percentage decline over the measurement period.
- **Expense Ratio**: Annual fee charged by the fund house as a percentage of AUM.
- **Exit Load**: Percentage fee charged when redeeming units within a specified holding period.

## Cleaning Rules Applied

- **Generic rules (all 10 files)**: Stripped leading/trailing whitespace on text columns, removed exact duplicate rows, parsed date/month columns to `yyyy-mm-dd` (month columns normalized to the first day of the month `yyyy-mm-01`), and logged null counts.
- **01_fund_master**: Parsed `launch_date`, checked `expense_ratio_pct` against `0.1..2.5`, and enforced unique `amfi_code`.
- **02_nav_history**: Sorted by `(amfi_code, date)`, deduplicated `(amfi_code, date)` keeping last, dropped `nav <= 0`, reindexed each fund to every calendar day from its first to last date, forward-filled `nav` across weekends/holidays, and added `is_filled` (`1` for filled rows, `0` for original rows).
- **07_scheme_performance**: Coerced numeric columns with `pd.to_numeric(errors='coerce')`, added `expense_ratio_flag` (`1` if outside `0.1..2.5`), and populated `anomaly_flags` for `expense_ratio_pct` outside `0.1..2.5`, `return_*_pct` outside `-100..100`, `beta` outside `0..2`, `sharpe_ratio < 0`, `max_drawdown_pct > 0`, and `morningstar_rating` outside `1..5`.
- **08_investor_transactions**: Standardized `transaction_type` case-insensitively to `SIP`, `Lumpsum`, or `Redemption` (dropping unmapped values), enforced numeric `amount_inr > 0`, parsed `transaction_date` (ISO with dayfirst fallback), validated `kyc_status` in `{Verified, Pending}`, and dropped orphan `amfi_code` values not present in `01_fund_master`.
- **Other files**: Enforced `> 0` on `*_crore` (except `net_inflow_crore` which can be negative for net outflows), `close_value`, `market_value_cr`, and `current_price_inr`; enforced `weight_pct` in `0..100`.

---

## Tables

### `dim_fund`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `amfi_code` | INTEGER (PK) | Unique AMFI scheme identifier | `01_fund_master.csv` -> `amfi_code` |
| `fund_house` | TEXT | Asset Management Company (AMC) name | `01_fund_master.csv` -> `fund_house` |
| `scheme_name` | TEXT | Mutual fund scheme name | `01_fund_master.csv` -> `scheme_name` |
| `category` | TEXT | Broad scheme category (e.g., Equity, Debt, Hybrid) | `01_fund_master.csv` -> `category` |
| `sub_category` | TEXT | SEBI sub-category classification | `01_fund_master.csv` -> `sub_category` |
| `plan` | TEXT | Plan type (e.g., Direct, Regular) | `01_fund_master.csv` -> `plan` |
| `launch_date` | TEXT | Scheme inception date (`yyyy-mm-dd`) | `01_fund_master.csv` -> `launch_date` |
| `benchmark` | TEXT | Benchmark index name | `01_fund_master.csv` -> `benchmark` |
| `expense_ratio_pct` | REAL | Annual expense ratio (%) | `01_fund_master.csv` -> `expense_ratio_pct` |
| `exit_load_pct` | REAL | Exit load fee (%) | `01_fund_master.csv` -> `exit_load_pct` |
| `min_sip_amount` | REAL | Minimum SIP installment amount (INR) | `01_fund_master.csv` -> `min_sip_amount` |
| `min_lumpsum_amount` | REAL | Minimum lumpsum investment amount (INR) | `01_fund_master.csv` -> `min_lumpsum_amount` |
| `fund_manager` | TEXT | Primary fund manager name | `01_fund_master.csv` -> `fund_manager` |
| `risk_category` | TEXT | Riskometer category | `01_fund_master.csv` -> `risk_category` |
| `sebi_category_code` | TEXT | SEBI category code | `01_fund_master.csv` -> `sebi_category_code` |

### `dim_date`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `date_key` | INTEGER (PK) | Calendar date key in `yyyymmdd` integer format | Derived from min/max dates across all fact files |
| `full_date` | TEXT | ISO date string (`yyyy-mm-dd`) | Derived |
| `year` | INTEGER | Calendar year | Derived |
| `quarter` | INTEGER | Calendar quarter (1-4) | Derived |
| `month` | INTEGER | Calendar month number (1-12) | Derived |
| `month_name` | TEXT | Full month name | Derived |
| `year_month` | TEXT | Year and month (`yyyy-mm`) | Derived |
| `day` | INTEGER | Day of month (1-31) | Derived |
| `day_of_week` | INTEGER | Day of week (0=Monday .. 6=Sunday) | Derived |
| `day_name` | TEXT | Full weekday name | Derived |
| `is_weekend` | INTEGER | Weekend indicator (`1` = Sat/Sun, `0` = Mon-Fri) | Derived |

### `fact_nav`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `amfi_code` | INTEGER (PK, FK) | AMFI scheme identifier referencing `dim_fund` | `02_nav_history.csv` -> `amfi_code` |
| `date_key` | INTEGER (PK, FK) | Calendar date key referencing `dim_date` | `02_nav_history.csv` -> `date` |
| `nav` | REAL | Net Asset Value per unit (INR) | `02_nav_history.csv` -> `nav` |
| `is_filled` | INTEGER | `1` if forward-filled for weekend/holiday, `0` if original | Derived during cleaning |
| `daily_return_pct` | REAL | `(nav_t / nav_prev - 1) * 100` between trading days; null on forward-filled days and the first NAV of each fund | Derived during load |

### `fact_transactions`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `transaction_id` | INTEGER (PK) | Surrogate auto-incremented transaction ID | Generated by SQLite |
| `investor_id` | TEXT | Unique investor identifier | `08_investor_transactions.csv` -> `investor_id` |
| `amfi_code` | INTEGER (FK) | AMFI scheme identifier referencing `dim_fund` | `08_investor_transactions.csv` -> `amfi_code` |
| `date_key` | INTEGER (FK) | Transaction date key referencing `dim_date` | `08_investor_transactions.csv` -> `transaction_date` |
| `transaction_type` | TEXT | Standardized type (`SIP`, `Lumpsum`, or `Redemption`) | `08_investor_transactions.csv` -> `transaction_type` |
| `amount_inr` | REAL | Transaction amount in INR (`> 0`) | `08_investor_transactions.csv` -> `amount_inr` |
| `state` | TEXT | Investor state | `08_investor_transactions.csv` -> `state` |
| `city` | TEXT | Investor city | `08_investor_transactions.csv` -> `city` |
| `city_tier` | TEXT | SEBI city classification (`T30` or `B30`) | `08_investor_transactions.csv` -> `city_tier` |
| `age_group` | TEXT | Investor age bracket | `08_investor_transactions.csv` -> `age_group` |
| `gender` | TEXT | Investor gender | `08_investor_transactions.csv` -> `gender` |
| `annual_income_lakh` | REAL | Investor annual income in lakh INR | `08_investor_transactions.csv` -> `annual_income_lakh` |
| `payment_mode` | TEXT | Payment method used | `08_investor_transactions.csv` -> `payment_mode` |
| `kyc_status` | TEXT | KYC verification status (`Verified` or `Pending`) | `08_investor_transactions.csv` -> `kyc_status` |

### `fact_performance`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `amfi_code` | INTEGER (PK, FK) | AMFI scheme identifier referencing `dim_fund` | `07_scheme_performance.csv` -> `amfi_code` |
| `return_1yr_pct` | REAL | 1-year annualized return (%) | `07_scheme_performance.csv` -> `return_1yr_pct` |
| `return_3yr_pct` | REAL | 3-year annualized return (%) | `07_scheme_performance.csv` -> `return_3yr_pct` |
| `return_5yr_pct` | REAL | 5-year annualized return (%) | `07_scheme_performance.csv` -> `return_5yr_pct` |
| `benchmark_3yr_pct` | REAL | 3-year benchmark return (%) | `07_scheme_performance.csv` -> `benchmark_3yr_pct` |
| `alpha` | REAL | Scheme alpha (%) | `07_scheme_performance.csv` -> `alpha` |
| `beta` | REAL | Scheme beta | `07_scheme_performance.csv` -> `beta` |
| `sharpe_ratio` | REAL | Sharpe ratio | `07_scheme_performance.csv` -> `sharpe_ratio` |
| `sortino_ratio` | REAL | Sortino ratio | `07_scheme_performance.csv` -> `sortino_ratio` |
| `std_dev_ann_pct` | REAL | Annualized standard deviation (%) | `07_scheme_performance.csv` -> `std_dev_ann_pct` |
| `max_drawdown_pct` | REAL | Maximum drawdown (%) | `07_scheme_performance.csv` -> `max_drawdown_pct` |
| `aum_crore` | REAL | Scheme AUM in crore INR | `07_scheme_performance.csv` -> `aum_crore` |
| `expense_ratio_pct` | REAL | Scheme expense ratio (%) | `07_scheme_performance.csv` -> `expense_ratio_pct` |
| `morningstar_rating` | REAL | Morningstar star rating (1-5) | `07_scheme_performance.csv` -> `morningstar_rating` |
| `risk_grade` | TEXT | Qualitative risk grade | `07_scheme_performance.csv` -> `risk_grade` |
| `expense_ratio_flag` | INTEGER | `1` if `expense_ratio_pct` outside `0.1..2.5`, else `0` | Derived during cleaning |
| `anomaly_flags` | TEXT | Semicolon-separated list of validation anomaly flags | Derived during cleaning |

### `fact_aum`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `fund_house` | TEXT (PK) | Asset Management Company (AMC) name | `03_aum_by_fund_house.csv` -> `fund_house` |
| `date_key` | INTEGER (PK, FK) | Reporting date key referencing `dim_date` | `03_aum_by_fund_house.csv` -> `date` |
| `aum_lakh_crore` | REAL | Fund house AUM in lakh crore INR | `03_aum_by_fund_house.csv` -> `aum_lakh_crore` |
| `aum_crore` | REAL | Fund house AUM in crore INR | `03_aum_by_fund_house.csv` -> `aum_crore` |
| `num_schemes` | INTEGER | Number of schemes managed | `03_aum_by_fund_house.csv` -> `num_schemes` |

### `fact_sip_inflows`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `date_key` | INTEGER (PK, FK) | First day of month date key referencing `dim_date` | `04_monthly_sip_inflows.csv` -> `month` |
| `sip_inflow_crore` | REAL | Monthly SIP inflows in crore INR | `04_monthly_sip_inflows.csv` -> `sip_inflow_crore` |
| `active_sip_accounts_crore` | REAL | Active SIP accounts in crore | `04_monthly_sip_inflows.csv` -> `active_sip_accounts_crore` |
| `new_sip_accounts_lakh` | REAL | Newly registered SIP accounts in lakh | `04_monthly_sip_inflows.csv` -> `new_sip_accounts_lakh` |
| `sip_aum_lakh_crore` | REAL | Total SIP AUM in lakh crore INR | `04_monthly_sip_inflows.csv` -> `sip_aum_lakh_crore` |
| `yoy_growth_pct` | REAL | Year-over-year SIP inflow growth (%; NULL for first 12 months) | `04_monthly_sip_inflows.csv` -> `yoy_growth_pct` |

### `fact_category_inflows`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `date_key` | INTEGER (PK, FK) | First day of month date key referencing `dim_date` | `05_category_inflows.csv` -> `month` |
| `category` | TEXT (PK) | Mutual fund category | `05_category_inflows.csv` -> `category` |
| `net_inflow_crore` | REAL | Monthly net inflow/outflow in crore INR | `05_category_inflows.csv` -> `net_inflow_crore` |

### `fact_industry_folios`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `date_key` | INTEGER (PK, FK) | First day of month date key referencing `dim_date` | `06_industry_folio_count.csv` -> `month` |
| `total_folios_crore` | REAL | Total industry folios in crore | `06_industry_folio_count.csv` -> `total_folios_crore` |
| `equity_folios_crore` | REAL | Equity category folios in crore | `06_industry_folio_count.csv` -> `equity_folios_crore` |
| `debt_folios_crore` | REAL | Debt category folios in crore | `06_industry_folio_count.csv` -> `debt_folios_crore` |
| `hybrid_folios_crore` | REAL | Hybrid category folios in crore | `06_industry_folio_count.csv` -> `hybrid_folios_crore` |
| `others_folios_crore` | REAL | Other category folios in crore | `06_industry_folio_count.csv` -> `others_folios_crore` |

### `fact_holdings`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `holding_id` | INTEGER (PK) | Surrogate auto-incremented holding ID | Generated by SQLite |
| `amfi_code` | INTEGER (FK) | AMFI scheme identifier referencing `dim_fund` | `09_portfolio_holdings.csv` -> `amfi_code` |
| `stock_symbol` | TEXT | Equity ticker symbol | `09_portfolio_holdings.csv` -> `stock_symbol` |
| `stock_name` | TEXT | Company name | `09_portfolio_holdings.csv` -> `stock_name` |
| `sector` | TEXT | Industry sector | `09_portfolio_holdings.csv` -> `sector` |
| `weight_pct` | REAL | Portfolio allocation weight (%; `0..100`) | `09_portfolio_holdings.csv` -> `weight_pct` |
| `market_value_cr` | REAL | Holding market value in crore INR | `09_portfolio_holdings.csv` -> `market_value_cr` |
| `current_price_inr` | REAL | Stock price in INR | `09_portfolio_holdings.csv` -> `current_price_inr` |
| `date_key` | INTEGER (FK) | Portfolio disclosure date key referencing `dim_date` | `09_portfolio_holdings.csv` -> `portfolio_date` |

### `fact_benchmark`

| Column | Type | Description / business definition | Source (raw file + column) |
| :--- | :--- | :--- | :--- |
| `index_name` | TEXT (PK) | Market benchmark index name | `10_benchmark_indices.csv` -> `index_name` |
| `date_key` | INTEGER (PK, FK) | Trading date key referencing `dim_date` | `10_benchmark_indices.csv` -> `date` |
| `close_value` | REAL | Index closing level | `10_benchmark_indices.csv` -> `close_value` |
