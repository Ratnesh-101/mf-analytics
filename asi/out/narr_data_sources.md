```json
{
  "heading": "Data Sources, Provenance and External Assumptions",
  "paragraphs": [
    "Every analytical figure in this report is computed from the 10 provided CSV files itemised in the bullets below apart from the industry totals quoted from the project brief. The brief states that NAVs are anchored to real historical values and simulated forward, and that investor transaction data is synthetically generated. The files span scheme launch dates from 1996-09-11 to 2015-12-28, daily NAVs and benchmark levels from 2022-01-03 to 2026-05-29, fund-house AUM, SIP and category inflows, folio counts, scheme performance snapshots, investor transactions, and portfolio holdings. During the pipeline these files were loaded into a SQLite warehouse of dimension and fact tables, listed in the bullets.",
    "The only external data feed is a live mfapi.in NAV pull saved to data/raw/live_nav_all.csv, covering 6 funds and 20635 rows. It is used solely to validate the live feed and to verify scheme renames — the older scheme names in 01_fund_master.csv map to the current API scheme names — and it is not used in any analytics table, so no reported figure depends on it.",
    "Industry totals of 81 lakh crore INR across 1,908 schemes (December 2025) come from the project brief; the AUM file covers only 10 tracked fund houses. Further external inputs are conventions. The risk-free rate of 6.5% per annum is set by the project brief for the scorecard Sharpe, Sortino, and Jensen alpha calculations; the fund recommender and the rolling Sharpe chart use a zero risk-free rate. Annualisation assumes 252 trading days per year for volatility, Sharpe, Sortino, alpha, and tracking error. Sector HHI bands are under 1500 Unconcentrated, 1500 to 2500 Moderate, above 2500 Concentrated — rule-of-thumb thresholds adapted from antitrust market concentration guidelines. T30/B30 is the SEBI classification for geographic retail penetration: T30, the top 30 cities by mutual fund AUM; B30, beyond the top 30.",
    "Another external input is the benchmark mapping from fund_master.benchmark in 01_fund_master.csv to the index_name values in 10_benchmark_indices.csv, for example NIFTY 100 TRI to NIFTY100 and NIFTY 50 TRI to NIFTY50; the remaining benchmarks map likewise. 3 funds lack a matching index: HDFC Short Term Debt Fund - Regular - Growth (CRISIL Short Term Bond Index), Axis Midcap Fund - Regular - Growth (NIFTY Midcap 50 TRI), and Mirae Asset Emerging Bluechip Fund - Regular - Growth (NIFTY Large Midcap 250 TRI)."
  ],
  "bullets": [
    "01_fund_master.csv: 40 rows, launch dates 1996-09-11 to 2015-12-28; 02_nav_history.csv: 64320 cleaned rows (46000 raw plus 18320 forward-filled), 2022-01-03 to 2026-05-29; 03_aum_by_fund_house.csv: 90 rows, 2022-03-31 to 2025-12-31 (9 dates).",
    "04_monthly_sip_inflows.csv: 48 rows, 2022-01-01 to 2025-12-01 (48 months); 05_category_inflows.csv: 144 rows, 2024-04-01 to 2025-03-01 (12 months); 06_industry_folio_count.csv: 21 rows, 2022-01-01 to 2025-12-01.",
    "07_scheme_performance.csv: 40 rows, snapshot of 40 schemes; 08_investor_transactions.csv: 32778 rows, 2024-01-01 to 2025-05-30; 09_portfolio_holdings.csv: 322 rows, 2025-12-31 snapshot; 10_benchmark_indices.csv: 8050 rows, 2022-01-03 to 2026-05-29.",
    "SQLite warehouse, rows per table: dim_fund 40; dim_date 1610; fact_nav 64320; fact_transactions 32778; fact_performance 40; fact_aum 90; fact_sip_inflows 48; fact_category_inflows 144; fact_industry_folios 21; fact_holdings 322; fact_benchmark 8050.",
    "NAVs are simulated forward from real anchors and transactions are synthetically generated; fund NAVs show near-zero beta and SIP dates are not monthly."
  ],
  "callout": "Analytics use the 10 provided CSV files, in which NAVs are simulated from real anchors and transactions are synthetically generated.",
  "chart_captions": {}
}
```
