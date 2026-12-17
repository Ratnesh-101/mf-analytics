# Data Quality Summary

## Files Overview

- **01_fund_master.csv**: 40 rows, 15 cols
- **02_nav_history.csv**: 46000 rows, 3 cols
- **03_aum_by_fund_house.csv**: 90 rows, 5 cols
- **04_monthly_sip_inflows.csv**: 48 rows, 6 cols
- **05_category_inflows.csv**: 144 rows, 3 cols
- **06_industry_folio_count.csv**: 21 rows, 6 cols
- **07_scheme_performance.csv**: 40 rows, 19 cols
- **08_investor_transactions.csv**: 32778 rows, 13 cols
- **09_portfolio_holdings.csv**: 322 rows, 8 cols
- **10_benchmark_indices.csv**: 8050 rows, 3 cols

## Anomalies

### 01_fund_master.csv
- Date-like text column 'launch_date' (dtype=str): 40/40 parseable as datetime

### 02_nav_history.csv
- Date-like text column 'date' (dtype=str): 46000/46000 parseable as datetime

### 03_aum_by_fund_house.csv
- Date-like text column 'date' (dtype=str): 90/90 parseable as datetime

### 04_monthly_sip_inflows.csv
- Nulls in 'yoy_growth_pct': 12 (25.00%)
- Date-like text column 'month' (dtype=str): 48/48 parseable as datetime

### 05_category_inflows.csv
- Date-like text column 'month' (dtype=str): 144/144 parseable as datetime

### 06_industry_folio_count.csv
- Date-like text column 'month' (dtype=str): 21/21 parseable as datetime

### 07_scheme_performance.csv
- None

### 08_investor_transactions.csv
- Date-like text column 'transaction_date' (dtype=str): 32778/32778 parseable as datetime

### 09_portfolio_holdings.csv
- Date-like text column 'portfolio_date' (dtype=str): 322/322 parseable as datetime

### 10_benchmark_indices.csv
- Date-like text column 'date' (dtype=str): 8050/8050 parseable as datetime

## AMFI Code Check

- Codes in fund_master missing from nav_history (0): []
- Codes in nav_history missing from fund_master (0): []
