# Prompt 1: Interactive Streamlit Dashboard (`dashboard/streamlit_app.py`)

## Role & Environment
You are a senior Python & Streamlit data visualization engineer.
- Python 3.13, `pandas` 3.x, `numpy`, `plotly`, `streamlit` 1.68 available.
- Use `pathlib.Path` only; NO hard-coded absolute paths (`ROOT = Path(__file__).resolve().parent.parent`).
- Simple, readable, modular code; minimal comments; no network access.
- Output format: return the COMPLETE file in a fenced code block preceded by the exact line:
  `FILE: dashboard/streamlit_app.py`
  No truncation, no placeholders, no TODOs, followed by at most 8 lines of notes.

## Objective
Build `dashboard/streamlit_app.py`, a 4-page interactive Mutual Fund Analytics dashboard (rubric D5 alternative to Power BI: "all 4 pages, every page needs at least 2 interactive filters/slicers, design quality") for Bluestock Mutual Fund Analytics (40 schemes: 34 Equity, 6 Debt; NAV history `2022-01-03`..`2026-05-29`; Rf = 6.5%, 252 trading days/year).

## Visual Design & Styling
- Page config: `st.set_page_config(page_title="Bluestock MF Analytics", page_icon="📊", layout="wide")`.
- Consistent colour palette across Plotly charts and custom KPI cards/headers:
  - Navy: `#1F2A44`
  - Teal: `#1B9AAA`
  - Light Grey background/cards: `#F3F5F8`
  - Red (alerts, negative returns, VaR, drawdowns): `#C0392B`
- Include units in all chart titles and axis labels (`crore INR`, `lakh crore INR`, `%`).
- Every page must handle empty filter selections gracefully with friendly `st.info(...)` / `st.warning(...)` messages and NEVER raise an exception for any filter combination.
- Add a consistent footer on every page with data caveats:
  - NAV window: `2022-01-03` to `2026-05-29` (~4.4 years; 5-year CAGR omitted).
  - Transactions window: `2024-01` to `2025-05`.
  - Benchmark note: `"fund NAVs show near-zero beta to the indices"`.

## Navigation & Caching
- Use `st.sidebar.radio("Navigation", ["Market Overview", "Fund Performance", "Investor Insights", "Risk & Recommender"], key="nav_page")` so `streamlit.testing.v1.AppTest` can switch pages deterministically.
- Load all CSVs from `ROOT / "data" / "processed"` using `@st.cache_data` functions. Filter `02_nav_history.csv` to `is_filled == 0` for all return, drawdown, rolling Sharpe, and correlation calculations.
- Import `recommend` from `scripts/recommender.py` by adding `str(ROOT / "scripts")` to `sys.path` if not present. Signature: `recommend(risk_appetite: str, top_n: int = 3) -> pd.DataFrame` returning columns `["pick", "scorecard_rank", "scheme_name", "fund_house", "category", "risk_grade", "sharpe", "cagr_3yr_pct", "expense_ratio_pct", "max_drawdown_pct"]` (valid `risk_appetite`: `"Low"`, `"Moderate"`, `"High"`).

## Input Files, Schemas & Sample Rows (all in `data/processed/`)

1. `01_fund_master.csv` (40 rows)
   Columns: `amfi_code` (int64), `fund_house` (str), `scheme_name` (str), `category` (str), `sub_category` (str), `plan` (str), `launch_date` (str), `benchmark` (str), `expense_ratio_pct` (float64), `exit_load_pct` (float64), `min_sip_amount` (int64), `min_lumpsum_amount` (int64), `fund_manager` (str), `risk_category` (str), `sebi_category_code` (str)
   Sample rows:
   ```csv
   amfi_code,fund_house,scheme_name,category,sub_category,plan,launch_date,benchmark,expense_ratio_pct,exit_load_pct,min_sip_amount,min_lumpsum_amount,fund_manager,risk_category,sebi_category_code
   119551,SBI Mutual Fund,SBI Bluechip Fund - Regular Plan - Growth,Equity,Large Cap,Regular,2006-02-14,NIFTY 100 TRI,1.54,1.0,500,1000,Sohini Andani,Moderate,EC01
   119552,SBI Mutual Fund,SBI Bluechip Fund - Direct Plan - Growth,Equity,Large Cap,Direct,2013-01-01,NIFTY 100 TRI,0.66,1.0,500,1000,Sohini Andani,Moderate,EC01
   119598,SBI Mutual Fund,SBI Small Cap Fund - Regular Plan - Growth,Equity,Small Cap,Regular,2009-09-09,BSE 250 SmallCap TRI,1.43,1.0,500,1000,R. Srinivasan,Very High,EC03
   ```

2. `02_nav_history.csv` (64,360 rows total; ~45,960 rows with `is_filled == 0`)
   Columns: `amfi_code` (int64), `date` (str yyyy-mm-dd), `nav` (float64), `is_filled` (int64: 0=trading day, 1=weekend/holiday fill)
   Sample rows:
   ```csv
   amfi_code,date,nav,is_filled
   100016,2022-01-03,520.4608,0
   100016,2022-01-04,515.0971,0
   100016,2022-01-05,521.7239,0
   ```

3. `03_aum_by_fund_house.csv` (9 snapshot dates)
   Columns: `date` (str), `fund_house` (str), `aum_lakh_crore` (float64), `aum_crore` (float64), `num_schemes` (int64)
   Sample rows:
   ```csv
   date,fund_house,aum_lakh_crore,aum_crore,num_schemes
   2022-03-31,SBI Mutual Fund,6.05,605000,186
   2022-03-31,ICICI Prudential MF,4.65,465000,216
   2022-03-31,HDFC Mutual Fund,4.35,435000,195
   ```

4. `04_monthly_sip_inflows.csv` (48 months: 2022-01-01 to 2025-12-01)
   Columns: `month` (str), `sip_inflow_crore` (float64), `active_sip_accounts_crore` (float64), `new_sip_accounts_lakh` (float64), `sip_aum_lakh_crore` (float64), `yoy_growth_pct` (float64, nullable)
   Sample rows:
   ```csv
   month,sip_inflow_crore,active_sip_accounts_crore,new_sip_accounts_lakh,sip_aum_lakh_crore,yoy_growth_pct
   2022-01-01,11517,4.91,9.1,4.8,
   2022-02-01,11438,4.93,8.2,4.85,
   2022-03-01,12328,5.09,10.5,5.01,
   ```

5. `05_category_inflows.csv` (12 months)
   Columns: `month` (str), `category` (str), `net_inflow_crore` (float64)
   Sample rows:
   ```csv
   month,category,net_inflow_crore
   2024-04-01,Large Cap,2413.0
   2024-04-01,Mid Cap,3897.0
   2024-04-01,Small Cap,3533.0
   ```

6. `06_industry_folio_count.csv`
   Columns: `month` (str), `total_folios_crore` (float64), `equity_folios_crore` (float64), `debt_folios_crore` (float64), `hybrid_folios_crore` (float64), `others_folios_crore` (float64)
   Sample rows:
   ```csv
   month,total_folios_crore,equity_folios_crore,debt_folios_crore,hybrid_folios_crore,others_folios_crore
   2022-01-01,13.26,9.28,1.86,0.8,1.33
   2022-04-01,13.91,9.74,1.95,0.83,1.39
   2022-07-01,13.85,9.69,1.94,0.83,1.38
   ```

7. `07_scheme_performance.csv`
   Columns: `amfi_code` (int64), `scheme_name` (str), `fund_house` (str), `category` (str), `plan` (str), `return_1yr_pct` (float64), `return_3yr_pct` (float64), `return_5yr_pct` (float64), `benchmark_3yr_pct` (float64), `alpha` (float64), `beta` (float64), `sharpe_ratio` (float64), `sortino_ratio` (float64), `std_dev_ann_pct` (float64), `max_drawdown_pct` (float64), `aum_crore` (float64), `expense_ratio_pct` (float64), `morningstar_rating` (float64), `risk_grade` (str: Low, Moderate, Moderately High, High, Very High), `expense_ratio_flag` (int64), `anomaly_flags` (str)
   Sample rows:
   ```csv
   amfi_code,scheme_name,fund_house,category,plan,return_1yr_pct,return_3yr_pct,return_5yr_pct,benchmark_3yr_pct,alpha,beta,sharpe_ratio,sortino_ratio,std_dev_ann_pct,max_drawdown_pct,aum_crore,expense_ratio_pct,morningstar_rating,risk_grade,expense_ratio_flag,anomaly_flags
   119551,SBI Bluechip Fund - Regular Plan - Growth,SBI Mutual Fund,Large Cap,Regular,12.42,12.36,14.45,11.49,0.87,0.89,0.88,1.29,14.0,-21.7,14288,1.54,4,Moderate,0,
   119552,SBI Bluechip Fund - Direct Plan - Growth,SBI Mutual Fund,Large Cap,Direct,15.25,11.3,14.23,9.52,1.78,0.87,0.81,1.29,14.0,-24.43,1231,0.66,3,Moderate,0,
   119598,SBI Small Cap Fund - Regular Plan - Growth,SBI Mutual Fund,Small Cap,Regular,24.56,23.39,20.67,22.16,1.23,0.89,0.94,1.35,25.0,-13.35,19259,1.43,5,Very High,0,
   ```

8. `08_investor_transactions.csv` (32,778 rows)
   Columns: `investor_id` (str), `transaction_date` (str), `amfi_code` (int64), `transaction_type` (str: SIP, Lumpsum, Redemption), `amount_inr` (float64), `state` (str), `city` (str), `city_tier` (str: T30, B30), `age_group` (str: 18-25, 26-35, 36-45, 46-55, 56+), `gender` (str), `annual_income_lakh` (float64), `payment_mode` (str), `kyc_status` (str: Verified, Pending)
   Sample rows:
   ```csv
   investor_id,transaction_date,amfi_code,transaction_type,amount_inr,state,city,city_tier,age_group,gender,annual_income_lakh,payment_mode,kyc_status
   INV003054,2024-01-01,119092,SIP,1834,Telangana,Hyderabad,T30,56+,Female,77.1,UPI,Verified
   INV002952,2024-01-01,148567,Redemption,392882,Punjab,Amritsar,B30,18-25,Male,7.1,Cheque,Verified
   INV003420,2024-01-01,118636,SIP,912,Haryana,Faridabad,B30,36-45,Male,47.2,Mandate,Verified
   ```

9. `10_benchmark_indices.csv`
   Columns: `date` (str), `index_name` (str: NIFTY50, NIFTY100, etc.), `close_value` (float64)
   Sample rows:
   ```csv
   date,index_name,close_value
   2022-01-03,NIFTY50,17492.79
   2022-01-04,NIFTY50,17689.64
   2022-01-05,NIFTY50,17835.05
   ```

10. `fund_scorecard.csv` (40 rows)
    Columns: `rank` (int64), `amfi_code` (int64), `scheme_name` (str), `fund_house` (str), `category` (str), `cagr_3yr_pct` (float64), `sharpe` (float64), `sortino` (float64), `alpha_annual_pct` (float64), `beta` (float64), `expense_ratio_pct` (float64), `max_drawdown_pct` (float64), `rank_3yr_return` (float64), `rank_sharpe` (float64), `rank_alpha` (float64), `rank_expense` (float64), `rank_drawdown` (float64), `score` (float64)
    Sample rows:
    ```csv
    rank,amfi_code,scheme_name,fund_house,category,cagr_3yr_pct,sharpe,sortino,alpha_annual_pct,beta,expense_ratio_pct,max_drawdown_pct,rank_3yr_return,rank_sharpe,rank_alpha,rank_expense,rank_drawdown,score
    1,148567,Mirae Asset Large Cap Fund - Regular - Growth,Mirae Asset MF,Equity,31.495335576695418,1.4482911703262602,2.385644373368819,26.98375144191807,0.023683558075848606,1.46,-11.265729075028275,92.5,100.0,85.0,45.0,82.5,84.75
    2,100033,HDFC Mid-Cap Opportunities Fund - Regular - Growth,HDFC Mutual Fund,Equity,33.75958695571646,1.0936987435346308,1.8291339615146944,27.19535450128533,0.0051035258305283,1.38,-16.217208574644847,97.5,85.0,87.5,60.0,52.5,82.25
    3,120505,ICICI Pru Midcap Fund - Regular - Growth,ICICI Prudential MF,Equity,29.64993404956926,1.1801011976606492,2.0293529404657464,29.26358334175106,0.0005490042506317283,1.36,-18.188513572116292,90.0,90.0,95.0,65.0,40.0,82.25
    ```

11. `var_cvar_report.csv` (40 rows)
    Columns: `amfi_code` (int64), `scheme_name` (str), `category` (str), `n_days` (int64), `var_95_pct` (float64), `cvar_95_pct` (float64), `var_99_pct` (float64), `worst_day_pct` (float64), `var_rank` (int64)
    Sample rows:
    ```csv
    amfi_code,scheme_name,category,n_days,var_95_pct,cvar_95_pct,var_99_pct,worst_day_pct,var_rank
    119599,SBI Small Cap Fund - Direct Plan - Growth,Equity,1149,-2.6859,-3.2384,-3.6078,-4.5429,1
    119095,Axis Small Cap Fund - Regular - Growth,Equity,1149,-2.6188,-3.1667,-3.4203,-4.8367,2
    101207,ABSL Small Cap Fund - Regular - Growth,Equity,1149,-2.6021,-3.2459,-3.7071,-5.1847,3
    ```

12. `sector_hhi.csv` (34 equity funds)
    Columns: `amfi_code` (int64), `scheme_name` (str), `n_sectors` (int64), `top_sector` (str), `top_sector_weight` (float64), `hhi_sector` (float64), `hhi_sector_norm` (float64), `hhi_stock` (float64), `band` (str)
    Sample rows:
    ```csv
    amfi_code,scheme_name,n_sectors,top_sector,top_sector_weight,hhi_sector,hhi_sector_norm,hhi_stock,band
    119092,Axis Bluechip Fund - Regular - Growth,7,IT,48.69,2967.69,0.2968,2064.48,Concentrated
    148569,Mirae Asset Tax Saver Fund - Regular - Growth,7,Banking,39.82,2549.92,0.255,1493.96,Concentrated
    125498,HDFC Mid-Cap Opportunities Fund - Direct - Growth,6,Banking,41.2,2531.55,0.2532,1524.14,Concentrated
    ```

13. `sip_continuity.csv` (1,362 SIP investors)
    Columns: `investor_id` (str), `n_sips` (int64), `avg_gap_days` (float64), `at_risk` (bool)
    Sample rows:
    ```csv
    investor_id,n_sips,avg_gap_days,at_risk
    INV000004,6,85.4,True
    INV000008,6,70.4,True
    INV000010,6,64.8,True
    ```

## Required 4 Pages & Features

### Page 1: Market Overview
- **Slicers (3):**
  1. Year range slider (`st.slider`, min..max year across AUM/SIP/folios/category inflows, e.g., 2022..2025).
  2. Fund house multiselect (`st.multiselect`, default all or top fund houses).
  3. Category multiselect (`st.multiselect` for category inflows).
- **KPI Cards (`st.metric`):**
  - SBI Mutual Fund AUM share on latest filtered snapshot (e.g., 19.92% on 2025-12-31).
  - SIP Inflow All-Time High (ATH) in filtered range (e.g., 31,002 crore INR).
  - Industry Folio Growth Multiple (latest/earliest in range, e.g., 1.97x).
- **Visuals (4 Plotly charts):**
  1. AUM by fund house grouped bar chart by year-snapshot (`aum_lakh_crore`, unit `lakh crore INR`).
  2. Monthly SIP inflow trend line/area chart (`sip_inflow_crore`, unit `crore INR`) with ATH annotation marker/text.
  3. Industry folio growth stacked/grouped area or line chart showing total folios and Equity vs Debt split (`crore`).
  4. Category net inflow heatmap (`month` vs `category`, `net_inflow_crore` in `crore INR`).

### Page 2: Fund Performance
- **Slicers (5):**
  1. Category multiselect (`Equity`, `Debt`).
  2. Fund house multiselect.
  3. Risk grade multiselect (from `07_scheme_performance.csv`: `Low`, `Moderate`, `Moderately High`, `High`, `Very High`).
  4. Date range (`st.date_input` or slider within `2022-01-03`..`2026-05-29`).
  5. Multi-fund picker (`st.multiselect` of scheme names, defaulting to top 3 scorecard funds).
- **Visuals:**
  1. Sortable Fund Scorecard table (`st.dataframe` with filtered scorecard columns: `rank`, `scheme_name`, `fund_house`, `category`, `cagr_3yr_pct`, `sharpe`, `sortino`, `alpha_annual_pct`, `beta`, `expense_ratio_pct`, `max_drawdown_pct`, `score`).
  2. Rebased NAV line chart (base = 100 at start of selected date range) for selected funds vs NIFTY50 & NIFTY100 indices (`is_filled == 0`).
  3. 3-Year CAGR (%) vs Sharpe Ratio scatter plot (coloured by category, sized by score).
  4. Drawdown (%) time-series chart for selected funds (`(nav / nav.cummax() - 1) * 100`).
  5. Expense Ratio (%) vs 3-Year CAGR (%) scatter plot.

### Page 3: Investor Insights
- **Slicers (5):**
  1. Age group multiselect (`18-25`, `26-35`, `36-45`, `46-55`, `56+`).
  2. State multiselect.
  3. City tier multiselect (`T30`, `B30`).
  4. Transaction type multiselect (`SIP`, `Lumpsum`, `Redemption`).
  5. Date range (`2024-01-01`..`2025-05-30`).
- **Visuals:**
  1. Age group & gender mix (grouped/stacked bar chart of transaction count or amount).
  2. SIP amount by state (horizontal bar chart, top 15 states, `crore INR` or `lakh INR`).
  3. T30 vs B30 city tier split (bar/donut chart) & Payment mode breakdown.
  4. KYC status breakdown (`Verified` vs `Pending`).
  5. Investor cohort table (grouped by first-transaction year: `cohort`, `n_investors`, `avg_sip_inr`, `total_invested_cr`).
  6. SIP continuity histogram (`avg_gap_days` from `sip_continuity.csv`, vertical line at 35-day threshold).

### Page 4: Risk & Recommender
- **Slicers (4):**
  1. Category multiselect (`Equity`, `Debt`).
  2. Rolling Sharpe window length slider (`st.slider`, min=60, max=252, value=126, step=21).
  3. VaR confidence selector (`st.radio` or `st.selectbox`: `"95%"` or `"99%"`).
  4. Fund multiselect for rolling Sharpe & correlation heatmap (default top 5 scorecard funds).
- **Visuals:**
  1. VaR / CVaR horizontal bar chart (`var_95_pct` & `cvar_95_pct`, or `var_99_pct` when 99% selected, unit `%`).
  2. Rolling Sharpe ratio line chart for chosen funds (`(rolling_mean - 0.065/252) / rolling_std * sqrt(252)`).
  3. Sector HHI concentration bar chart (`hhi_sector` from `sector_hhi.csv`, coloured by `band`).
  4. Return correlation heatmap for chosen funds (daily returns from `02_nav_history.csv` `is_filled == 0`).
  5. **Fund Recommender Widget**: Risk appetite `st.radio("Risk Appetite", ["Low", "Moderate", "High"], index=1, key="rec_risk")` + Top-N `st.slider("Top N Funds", 1, 10, 3, key="rec_top_n")` calling `recommend(risk_appetite, top_n)` and displaying the result table with an educational disclaimer.

## Acceptance Criteria
1. `dashboard/streamlit_app.py` exists, compiles cleanly, and imports without side-effect errors.
2. Runs via `streamlit run dashboard/streamlit_app.py` and headless via `streamlit.testing.v1.AppTest` on all 4 pages in < 120 seconds with zero exceptions.
3. Changing any slicer value on any page reruns without exception, including empty multiselects.
4. KPI values and scorecard/VaR numbers match `data/processed/fund_scorecard.csv`, `var_cvar_report.csv`, and `03_aum_by_fund_house.csv`.
