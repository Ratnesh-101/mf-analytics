```json
{
  "heading": "Limitations and Caveats",
  "paragraphs": [
    "The project brief states that NAVs are anchored to real historical values and simulated forward, and that investor transaction data is synthetically generated. NAV-based performance, risk and ranking results, and all investor-behaviour results, therefore describe this dataset rather than live markets or real investors. Fund rankings demonstrate the method and are not investment advice. AUM covers 10 tracked fund houses only; the brief puts the industry at 81 lakh crore INR across 1,908 schemes.",
    "The benchmark regressions offer little statistical traction. Median |beta| is 0.02 and median R-squared is 0.00, so fund NAVs behave unlike the benchmark indices and the fitted relationships explain almost none of NAV variation. Alpha and beta should not be read as market exposure or manager skill; they are artifacts of near-zero co-movement. In the supplied dataset, the gap between NIFTY50 3-yr total return of -25.00% (-9.14% CAGR) and the 31.31% mean 3-yr CAGR for top-5 funds makes the same point from the performance side.",
    "Transaction records run from 2024-01-01 to 2025-05-30 across 32,778 records, and SIP dates are not strictly monthly. The median inter-SIP gap is 64.69 days, and 97.80% of SIP investors are flagged at >35 days, so the gap-based SIP continuity flag is triggered by routine spacing rather than by genuine cessation. Continuity statistics should be interpreted as descriptions of transaction spacing, not as measures of investor persistence.",
    "NAV history spans 4.40 years (2022-01-03 to 2026-05-29), so 5-year CAGR cannot be computed from NAVs. The processed NAV series is forward-filled on a calendar-day grid and carries an is_filled flag; return-based metrics are computed on the original trading-day rows only, so any analysis that includes the filled rows would see zero-return days and lower volatility.",
    "Scheme codes in 01_fund_master.csv (40 schemes) differ from live AMFI codes in live_nav_all.csv (6 funds), and 3 funds have benchmarks not present in 10_benchmark_indices.csv. Separately, computed NAV-based metrics differ from those in 07_scheme_performance.csv, a single snapshot of 40 schemes that does not state its calculation windows: Spearman rank correlations are 0.18 for 3-year CAGR and -0.22 for Sharpe ratio. The AUM file has 9 snapshot dates (2022-03-31 to 2025-12-31), and category-flow analytics add only 12 monthly observations (2024-04-01 to 2025-03-01), further limiting generalization."
  ],
  "bullets": [
    "Median |beta| is 0.02 and median R-squared is 0.00, so alpha and beta estimates carry little benchmark-based meaning.",
    "SIP dates are not strictly monthly: median inter-SIP gap is 64.69 days, with 97.80% of SIP investors flagged at >35 days.",
    "Forward-filled NAV rows are flagged is_filled and should be excluded from return calculations.",
    "3 funds in 01_fund_master.csv have benchmarks not present in 10_benchmark_indices.csv, limiting benchmark-relative coverage.",
    "Scorecard Sharpe, Sortino, and alpha assume a constant 6.5% annual risk-free rate; the recommender and rolling Sharpe chart use a zero rate, so their Sharpe values are not comparable."
  ],
  "callout": "Because fund NAVs behave unlike the benchmark indices (median |beta| 0.02, median R-squared 0.00), alpha, beta, and benchmark-relative conclusions should be treated as indicative, not definitive.",
  "chart_captions": {}
}
```
