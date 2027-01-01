```json
{
  "heading": "Benchmark Comparison and Tracking Error",
  "paragraphs": [
    "In the supplied dataset, all seven indices in 10_benchmark_indices.csv span 1149 days, and their profiles diverge widely. Returns over the last three calendar years (2023-05-29 to 2026-05-29) run from -25.0% for NIFTY50, the only negative figure, to 195.56% for BSE_SMALLCAP, with 3-year CAGRs from -9.14% to 43.51%; NIFTY100 returned a positive 28.53%. Annualised volatility spans 0.52% (CRISIL_LIQUID) to 22.14% (BSE_SMALLCAP), and max drawdowns -0.11% (CRISIL_LIQUID) to -34.61% (NIFTY50). On the debt side, CRISIL_GILT returned 48.72% over three years (CAGR 14.14%, volatility 4.13%, drawdown -3.02%) and CRISIL_LIQUID 22.17% (CAGR 6.9%).",
    "Using the mapping from fund_master.benchmark to index_name, 37 schemes fall into seven benchmark groups; 18 of them, or 48.65%, post a 3-year CAGR above that of their mapped benchmark. Outperformance concentrates in the large-cap groups: 12 of 14 NIFTY100 funds beat their benchmark (85.71%), as do both NIFTY50 funds (100.0%). No fund beats BSE_SMALLCAP (0 of 6) or CRISIL_GILT (0 of 2); NIFTY500 shows 1 of 4 (25.0%), while CRISIL_LIQUID (1 of 3) and NIFTY_MIDCAP150 (2 of 6) each show 33.33%.",
    "Three schemes remain unmapped because their declared benchmarks do not match any of the seven indices: HDFC Short Term Debt Fund - Regular - Growth (CRISIL Short Term Bond Index), Axis Midcap Fund - Regular - Growth (NIFTY Midcap 50 TRI), and Mirae Asset Emerging Bluechip Fund - Regular - Growth (NIFTY Large Midcap 250 TRI). These three are excluded from the group-level outperformance counts above.",
    "Tracking error is computed for the five top-ranked funds against NIFTY50 and NIFTY100. The five largest of these ten readings are Axis Midcap Fund versus NIFTY100 at 23.98% and NIFTY50 at 23.88%, ICICI Pru Midcap Fund versus NIFTY100 at 23.27% and NIFTY50 at 22.84%, and HDFC Mid-Cap Opportunities Fund versus NIFTY50 at 22.82%. With median absolute beta of 0.02 and median R-squared of 0.0, fund NAVs show near-zero beta to the indices, so these errors reflect weak co-movement rather than tight replication."
  ],
  "bullets": [
    "In the supplied dataset, NIFTY50: 3-year return -25.0%, 3-year CAGR -9.14%, annualised volatility 12.87%, max drawdown -34.61%.",
    "NIFTY100: 3-year return 28.53%, 3-year CAGR 8.73%, annualised volatility 12.89%, max drawdown -33.0%.",
    "NIFTY500: 3-year return 100.15%, 3-year CAGR 26.02%, annualised volatility 13.87%, max drawdown -8.96%.",
    "NIFTY_MIDCAP150: 3-year return 100.36%, 3-year CAGR 26.07%, annualised volatility 17.83%, max drawdown -16.85%.",
    "BSE_SMALLCAP: 3-year return 195.56%, 3-year CAGR 43.51%, annualised volatility 22.14%, max drawdown -20.26%."
  ],
  "callout": "In the supplied dataset, only 18 of 37 mapped schemes (48.65%) beat their benchmark's 3-year CAGR, and median absolute beta of 0.02 shows fund NAVs barely track the indices.",
  "chart_captions": {
    "benchmark_comparison": "Top-5 funds versus NIFTY50 and NIFTY100, rebased to 100. In the supplied dataset NIFTY50 returned -25.0% and NIFTY100 28.53%; the top-5 funds' average 3-year CAGR is 31.31%."
  }
}
```
