```json
{
  "heading": "Benchmark Comparison and Tracking Error",
  "paragraphs": [
    "All seven indices in 10_benchmark_indices.csv span 1149 days, and their profiles diverge widely. Three-year returns run from -23.66% for NIFTY50, the only negative figure, to 154.03% for BSE_SMALLCAP, with 3-year CAGRs from -8.6% to 36.45%; NIFTY100 returned a positive 24.26%. Annualised volatility spans 0.52% (CRISIL_LIQUID) to 22.14% (BSE_SMALLCAP), and max drawdowns -0.11% (CRISIL_LIQUID) to -34.61% (NIFTY50). On the debt side, CRISIL_GILT returned 48.31% over three years (CAGR 14.04%, volatility 4.13%, drawdown -3.02%) and CRISIL_LIQUID 21.14% (CAGR 6.6%).",
    "Using the mapping from fund_master.benchmark to index_name, 37 schemes fall into seven benchmark groups; 17 of them, or 45.95%, post a 3-year CAGR above that of their mapped benchmark. Outperformance concentrates in the large-cap groups: 12 of 14 NIFTY100 funds beat their benchmark (85.71%), as do both NIFTY50 funds (100.0%). No fund beats BSE_SMALLCAP (0 of 6), NIFTY500 (0 of 4), or CRISIL_GILT (0 of 2); CRISIL_LIQUID (1 of 3) and NIFTY_MIDCAP150 (2 of 6) each show 33.33%.",
    "Three schemes remain unmapped because their declared benchmarks do not match any of the seven indices: HDFC Short Term Debt Fund - Regular - Growth (CRISIL Short Term Bond Index), Axis Midcap Fund - Regular - Growth (NIFTY Midcap 50 TRI), and Mirae Asset Emerging Bluechip Fund - Regular - Growth (NIFTY Large Midcap 250 TRI). These three are excluded from the group-level outperformance counts above.",
    "The five largest tracking-error readings are ICICI Pru Midcap Fund - Regular - Growth versus NIFTY50 at 22.84%; HDFC Mid-Cap Opportunities Fund - Regular - Growth at 22.82% versus NIFTY50 and 22.5% versus NIFTY100; and Mirae Asset Large Cap Fund - Regular - Growth at 19.19% versus NIFTY50 and 18.8% versus NIFTY100. With median absolute beta of 0.02 and median R-squared of 0.0, fund NAVs show near-zero beta to the indices, so these errors reflect weak co-movement rather than tight replication."
  ],
  "bullets": [
    "NIFTY50: 3-year return -23.66%, 3-year CAGR -8.6%, annualised volatility 12.87%, max drawdown -34.61%.",
    "NIFTY100: 3-year return 24.26%, 3-year CAGR 7.51%, annualised volatility 12.89%, max drawdown -33.0%.",
    "NIFTY500: 3-year return 103.49%, 3-year CAGR 26.72%, annualised volatility 13.87%, max drawdown -8.96%.",
    "NIFTY_MIDCAP150: 3-year return 91.96%, 3-year CAGR 24.28%, annualised volatility 17.83%, max drawdown -16.85%.",
    "BSE_SMALLCAP: 3-year return 154.03%, 3-year CAGR 36.45%, annualised volatility 22.14%, max drawdown -20.26%."
  ],
  "callout": "Only 17 of 37 mapped schemes (45.95%) beat their benchmark's 3-year CAGR, and median absolute beta of 0.02 shows fund NAVs barely track the indices.",
  "chart_captions": {
    "benchmark_comparison": "Top-5 funds' average 3-year CAGR of 31.31% versus NIFTY50's -25.0% and NIFTY100's 24.26% three-year total returns."
  }
}
```
