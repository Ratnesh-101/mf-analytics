# Prompt 2: Power BI Desktop Build Specification (`dashboard/POWERBI_SPEC.md`)

## Role & Environment
You are a senior Business Intelligence Architect & DAX specialist.
- Output format: return the COMPLETE markdown document in a fenced code block preceded by the exact line:
  `FILE: dashboard/POWERBI_SPEC.md`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Write a comprehensive, step-by-step Power BI Desktop build guide (`dashboard/POWERBI_SPEC.md`) so teammates can produce `dashboard/bluestock_mf.pbix` in 1–2 hours. Every table name, column name, relationship, DAX measure, visual configuration, theme JSON, and QA verification figure must match the real project data.

## Project Data Sources (Star Schema & CSVs)
Teammates may import either the cleaned CSVs from `data/processed/` or the SQLite warehouse `data/db/bluestock_mf.db` via SQLite ODBC driver (built by `python scripts/etl_pipeline.py` using `sql/schema.sql`). Document both options clearly, noting that CSV import is fastest and requires no ODBC driver setup.

### SQLite Star Schema (`sql/schema.sql`)
- `dim_fund` (`amfi_code` PK, `fund_house`, `scheme_name`, `category`, `sub_category`, `plan`, `launch_date`, `benchmark`, `expense_ratio_pct`, `exit_load_pct`, `min_sip_amount`, `min_lumpsum_amount`, `fund_manager`, `risk_category`, `sebi_category_code`) <- `01_fund_master.csv`
- `dim_date` (`date_key` PK yyyymmdd int, `full_date`, `year`, `quarter`, `month`, `month_name`, `year_month`, `day`, `day_of_week`, `day_name`, `is_weekend`) <- build in Power Query / DAX Calendar table
- `fact_nav` (`amfi_code` FK, `date_key` FK, `nav`, `is_filled`) <- `02_nav_history.csv`
- `fact_transactions` (`transaction_id` PK, `investor_id`, `amfi_code` FK, `date_key` FK, `transaction_type`, `amount_inr`, `state`, `city`, `city_tier`, `age_group`, `gender`, `annual_income_lakh`, `payment_mode`, `kyc_status`) <- `08_investor_transactions.csv`
- `fact_performance` (`amfi_code` PK/FK, `return_1yr_pct`, `return_3yr_pct`, `return_5yr_pct`, `benchmark_3yr_pct`, `alpha`, `beta`, `sharpe_ratio`, `sortino_ratio`, `std_dev_ann_pct`, `max_drawdown_pct`, `aum_crore`, `expense_ratio_pct`, `morningstar_rating`, `risk_grade`, `expense_ratio_flag`, `anomaly_flags`) <- `07_scheme_performance.csv`
- `fact_aum` (`fund_house`, `date_key` FK, `aum_lakh_crore`, `aum_crore`, `num_schemes`) <- `03_aum_by_fund_house.csv`
- `fact_sip_inflows` (`date_key` PK/FK, `sip_inflow_crore`, `active_sip_accounts_crore`, `new_sip_accounts_lakh`, `sip_aum_lakh_crore`, `yoy_growth_pct`) <- `04_monthly_sip_inflows.csv`
- `fact_category_inflows` (`date_key` FK, `category`, `net_inflow_crore`) <- `05_category_inflows.csv`
- `fact_industry_folios` (`date_key` PK/FK, `total_folios_crore`, `equity_folios_crore`, `debt_folios_crore`, `hybrid_folios_crore`, `others_folios_crore`) <- `06_industry_folio_count.csv`
- `fact_holdings` (`holding_id` PK, `amfi_code` FK, `stock_symbol`, `stock_name`, `sector`, `weight_pct`, `market_value_cr`, `current_price_inr`, `date_key` FK) <- `09_portfolio_holdings.csv`
- `fact_benchmark` (`index_name`, `date_key` FK, `close_value`) <- `10_benchmark_indices.csv`
- Additional computed CSVs in `data/processed/` to import:
  - `fund_scorecard.csv`: `rank, amfi_code, scheme_name, fund_house, category, cagr_3yr_pct, sharpe, sortino, alpha_annual_pct, beta, expense_ratio_pct, max_drawdown_pct, rank_3yr_return, rank_sharpe, rank_alpha, rank_expense, rank_drawdown, score`
  - `var_cvar_report.csv`: `amfi_code, scheme_name, category, n_days, var_95_pct, cvar_95_pct, var_99_pct, worst_day_pct, var_rank`
  - `sector_hhi.csv`: `amfi_code, scheme_name, n_sectors, top_sector, top_sector_weight, hhi_sector, hhi_sector_norm, hhi_stock, band`
  - `sip_continuity.csv`: `investor_id, n_sips, avg_gap_days, at_risk`

### Sample Rows for Key Tables
- `01_fund_master.csv`: `119551,SBI Mutual Fund,SBI Bluechip Fund - Regular Plan - Growth,Equity,Large Cap,Regular,2006-02-14,NIFTY 100 TRI,1.54,1.0,500,1000,Sohini Andani,Moderate,EC01`
- `02_nav_history.csv`: `100016,2022-01-03,520.4608,0`
- `03_aum_by_fund_house.csv`: `2022-03-31,SBI Mutual Fund,6.05,605000,186`
- `04_monthly_sip_inflows.csv`: `2022-01-01,11517,4.91,9.1,4.8,`
- `08_investor_transactions.csv`: `INV003054,2024-01-01,119092,SIP,1834,Telangana,Hyderabad,T30,56+,Female,77.1,UPI,Verified`

## Required Sections in `dashboard/POWERBI_SPEC.md`
1. **Prerequisites & Time Budget** (~1–2 hours, Power BI Desktop, target file `dashboard/bluestock_mf.pbix`).
2. **Data Import List**: Exact list of CSVs from `data/processed/` (and alternative SQLite ODBC instructions).
3. **Power Query Transformations**:
   - Promote headers, set exact data types (`amfi_code` as Whole Number, dates as Date, percentages as Decimal Number).
   - Filter `02_nav_history` (`is_filled = 0`) for trading-day return calculations, or create a `fact_nav_returns` Power Query / DAX calculated table computing daily returns `(nav / prev_nav - 1)` per `amfi_code`.
   - Build a `DimDate` table covering `2022-01-01` to `2026-12-31` (provide full DAX `CALENDAR` expression + Year, Quarter, Month, MonthName, YearMonth, IsWeekend columns, and mark as Date Table).
4. **Data Model & Relationships**:
   - Star schema diagram (ASCII/Mermaid) showing `dim_fund` (1 -> * `fact_nav`, `fact_transactions`, `fact_performance`, `fact_holdings`, `fund_scorecard`, `var_cvar_report`, `sector_hhi`) and `DimDate` (1 -> * all fact date columns). Specify Single cross-filter direction and active relationships.
5. **25+ Complete DAX Measures** (exact, copy-pasteable DAX syntax, organized in a `_Measures` display folder/table):
   - Industry & Market: Total Industry AUM (Lakh Cr), Latest Snapshot Date, SBI AUM (Lakh Cr), SBI AUM Share %, Total Monthly SIP (Cr), SIP ATH (Cr), SIP YoY Growth %, Total Folios (Cr), Folio Growth Multiple, Equity Folio Share %, Net Category Inflow (Cr).
   - Performance & Risk: Average 3Y CAGR %, Top Scorecard Score, Sharpe Ratio (Rf=6.5%), Daily Return (in returns table), Fund CAGR (Dynamic Date Range), 95% Daily VaR (`PERCENTILE.INC` on daily returns table), 99% Daily VaR (`PERCENTILE.INC`), Max Drawdown %, Average Expense Ratio %.
   - Investor Insights: Total Transaction Value (Cr), Net Invested (Cr) (`SIP + Lumpsum - Redemption`), Unique Investors, SIP Avg Ticket (INR), T30 Share %, B30 Share %, KYC Verified %, SIP-at-Risk % (from `sip_continuity`), Redemption Share %.
6. **4 Report Pages (each with named visuals: visual type, exact fields/measures, formatting, and >= 2 slicers)**:
   - Page 1: **Market Overview** (KPI cards, Clustered Column Chart AUM by Fund House & Year, Line Chart SIP Inflow Trend with ATH reference line, Area/Stacked Chart Folio Growth & Equity/Debt split, Matrix/Heatmap Category Inflows; Slicers: Year, Fund House, Category).
   - Page 2: **Fund Performance** (Scorecard Table, Rebased NAV Line Chart vs Benchmark, CAGR vs Sharpe Scatter, Drawdown Area Chart, Expense vs Return Scatter; Slicers: Category, Fund House, Risk Grade, Date Range, Scheme Name).
   - Page 3: **Investor Insights** (Age/Gender Stacked Bar, SIP by State Horizontal Bar, T30/B30 Donut, Payment Mode Bar, KYC Gauge/Card, Cohort Matrix; Slicers: Age Group, State, City Tier, Transaction Type, Date Range).
   - Page 4: **Risk & Holdings** (VaR/CVaR Bar Chart, Sector HHI Bar Chart, Top Holdings Table, Risk-Return Quadrant; Slicers: Category, Risk Grade, Band).
7. **Bookmarks, Drill-Through & Tooltips**:
   - Clear-All-Filters bookmark, Reset View bookmark, Fund Detail tooltip page.
8. **Power BI Theme JSON**:
   - Complete valid JSON block for `bluestock_theme.json` using the project palette: Navy `#1F2A44`, Teal `#1B9AAA`, Light Grey `#F3F5F8`, Red `#C0392B` (plus supporting neutral shades).
9. **QA Verification Checklist (Exact Expected Values from Real Data)**:
   - SBI AUM on `2025-12-31`: `12.50` lakh crore INR out of `62.74` lakh crore INR (`19.92%` share).
   - Monthly SIP ATH: `31,002.00` crore INR in `2025-12-01` (`+169.18%` from `11,517` crore in `2022-01-01`).
   - Industry folios: `13.26` crore (`2022-01-01`) -> `26.12` crore (`2025-12-01`), `1.97x` multiple, `69.98%` equity share.
   - Top scorecard fund: `Mirae Asset Large Cap Fund - Regular - Growth` (Rank #1, Score `84.75`, 3Y CAGR `31.50%`, Sharpe `1.45`).
   - Steepest 95% daily VaR: `SBI Small Cap Fund - Direct Plan - Growth` (`-2.69%` VaR, `-3.24%` CVaR).
   - Investor transactions: `32,778` transactions, `5,000` unique investors, `352.16` crore INR total, KYC Verified `91.97%`, T30 tx share `66.26%`, SIP-at-risk (>35 days) `97.80%` (`1,332` of `1,362` SIP investors).

## Acceptance Criteria
1. `dashboard/POWERBI_SPEC.md` is complete, self-contained, and requires no external guesswork.
2. All column/table names match `data/processed/*.csv` and `sql/schema.sql`.
3. All DAX measures use valid DAX syntax and exact column references.
4. All QA numbers match the verified dataset facts above.
