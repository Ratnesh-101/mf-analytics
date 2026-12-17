```json
{
  "heading": "Limitations and Caveats",
  "paragraphs": [
    "The benchmark regressions offer little statistical traction. Median |beta| is 0.02 and median R-squared is 0.00, so fund NAVs behave unlike the benchmark indices and the fitted relationships explain almost none of NAV variation. Alpha and beta should not be read as market exposure or manager skill; they are artifacts of near-zero co-movement. The gap between NIFTY50 3-yr total return of -25.00% (-9.14% CAGR) and the 31.31% mean 3-yr CAGR for top-5 funds makes the same point from the performance side.",
    "Transaction records run from 2024-01-01 to 2025-05-30 across 32,778 records, and SIP dates are not strictly monthly. The median inter-SIP gap is 64.69 days, and 97.80% of gaps are flagged at >35 days, so the gap-based SIP continuity flag is triggered by routine spacing rather than by genuine cessation. Continuity statistics should be interpreted as descriptions of transaction spacing, not as measures of investor persistence.",
    "NAV history spans 4.40 years (2022-01-03 to 2026-05-29), so 5-year CAGR cannot be computed from NAVs. Because the NAV series is forward-filled on a calendar-day grid, non-trading days inherit the prior NAV and register zero daily returns; this mechanically dilutes daily return volatility and can understate both drawdown depth and duration relative to trading-day calculations. Daily volatility, Sharpe, and drawdown figures should be read with this smoothing in mind.",
    "Because scheme codes in 01_fund_master.csv (40 schemes) differ from live AMFI codes in live_nav_all.csv (6 funds), and 3 funds have benchmarks not present in 10_benchmark_indices.csv, cross-table joins are imperfect. Computed NAV-based metrics can therefore differ from reported snapshot metrics in 07_scheme_performance.csv, which rest on 9 snapshot dates (2022-03-31 to 2025-12-31). Category-flow analytics add only 12 monthly observations (2024-04-01 to 2025-03-01), further limiting generalization."
  ],
  "bullets": [
    "Median |beta| is 0.02 and median R-squared is 0.00, so alpha and beta estimates carry little benchmark-based meaning.",
    "SIP dates are not strictly monthly: median inter-SIP gap is 64.69 days, with 97.80% flagged at >35 days.",
    "Calendar forward-fill of the NAV series inserts zero-return non-trading days, damping daily volatility and drawdown estimates.",
    "3 funds in 01_fund_master.csv have benchmarks not present in 10_benchmark_indices.csv, limiting benchmark-relative coverage.",
    "Sharpe, Sortino, and alpha assume a constant 6.5% annual risk-free rate, a simplification that affects risk-adjusted comparisons."
  ],
  "callout": "Because fund NAVs behave unlike the benchmark indices (median |beta| 0.02, median R-squared 0.00), alpha, beta, and benchmark-relative conclusions should be treated as indicative, not definitive.",
  "chart_captions": {}
}
```
