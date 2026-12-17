# Data Cleaning Log

## 01_fund_master.csv
- Raw rows: 40
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- expense_ratio_pct outside 0.1..2.5: 0
- Duplicate amfi_code rows dropped: 0
- Cleaned rows: 40
- Nulls after cleaning: none

## 02_nav_history.csv
- Raw rows: 46000
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- Duplicate (amfi_code, date) dropped (kept last): 0
- Rows with nav <= 0 dropped: 0
- Calendar forward-fill summary: original=46000, filled=18320, final=64320
- Cleaned rows: 64320
- Nulls after cleaning: none

## 03_aum_by_fund_house.csv
- Raw rows: 90
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- aum_lakh_crore <= 0 or non-numeric dropped: 0
- aum_crore <= 0 or non-numeric dropped: 0
- Cleaned rows: 90
- Nulls after cleaning: none

## 04_monthly_sip_inflows.csv
- Raw rows: 48
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: yoy_growth_pct: 12
- sip_inflow_crore <= 0 or non-numeric dropped: 0
- active_sip_accounts_crore <= 0 or non-numeric dropped: 0
- sip_aum_lakh_crore <= 0 or non-numeric dropped: 0
- Cleaned rows: 48
- Nulls after cleaning: yoy_growth_pct: 12

## 05_category_inflows.csv
- Raw rows: 144
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- net_inflow_crore <= 0 (net outflows kept): 0
- Cleaned rows: 144
- Nulls after cleaning: none

## 06_industry_folio_count.csv
- Raw rows: 21
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- total_folios_crore <= 0 or non-numeric dropped: 0
- equity_folios_crore <= 0 or non-numeric dropped: 0
- debt_folios_crore <= 0 or non-numeric dropped: 0
- hybrid_folios_crore <= 0 or non-numeric dropped: 0
- others_folios_crore <= 0 or non-numeric dropped: 0
- Cleaned rows: 21
- Nulls after cleaning: none

## 07_scheme_performance.csv
- Raw rows: 40
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- Values coerced to null by pd.to_numeric: none
- Flag expense_ratio_out_of_range: 0 (0 is valid)
- Flag return_1yr_out_of_range: 0 (0 is valid)
- Flag return_3yr_out_of_range: 0 (0 is valid)
- Flag return_5yr_out_of_range: 0 (0 is valid)
- Flag beta_out_of_range: 0 (0 is valid)
- Flag negative_sharpe: 0 (0 is valid)
- Flag positive_max_drawdown: 0 (0 is valid)
- Flag rating_out_of_range: 0 (0 is valid)
- Cleaned rows: 40
- Nulls after cleaning: none

## 08_investor_transactions.csv
- Raw rows: 32778
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- Unmapped transaction_type values: 0
- Dropped rows with non-numeric or <= 0 amount_inr: 0
- Unparseable transaction_date rows: 0
- Invalid kyc_status rows dropped: 0
- Orphan amfi_code rows not in fund_master dropped: 0
- Cleaned rows: 32778
- Nulls after cleaning: none

## 09_portfolio_holdings.csv
- Raw rows: 322
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- market_value_cr <= 0 or non-numeric dropped: 0
- current_price_inr <= 0 or non-numeric dropped: 0
- weight_pct outside 0..100 dropped: 0
- Cleaned rows: 322
- Nulls after cleaning: none

## 10_benchmark_indices.csv
- Raw rows: 8050
- Dropped exact duplicate rows: 0
- Nulls before file-specific rules: none
- close_value <= 0 or non-numeric dropped: 0
- Cleaned rows: 8050
- Nulls after cleaning: none
