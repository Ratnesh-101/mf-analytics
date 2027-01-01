```json
{
  "heading": "Conclusions and Recommended Next Steps",
  "paragraphs": [
    "The analysis spans 10 CSVs with 87,533 raw rows covering 40 schemes from 2022-01-03 to 2026-05-29, plus 32,778 transactions. Industry growth is substantial: monthly SIPs hit 31,002.00 crore INR in 2025-12-01, up +169.18%, while folios grew 1.97x to 26.12 crore, with 69.98% in equity. SBI Mutual Fund holds 12.50 lakh crore INR, 19.92% of the 62.74 lakh crore INR held by 10 tracked fund houses on 2025-12-31.",
    "At the scheme level, Mirae Asset Large Cap Fund - Regular - Growth tops the scorecard at #1, with a score of 84.75/100, a 3-yr CAGR of 31.50%, and a Sharpe ratio of 1.45. Risk is unevenly distributed: SBI Small Cap Fund - Direct Plan - Growth carries the steepest 95% daily VaR at -2.69% and CVaR at -3.24%, and sector HHI ranges from 1240.20 to 2967.69 across schemes.",
    "The composite scorecard (a weighted mix of 3-year CAGR, Sharpe, alpha, expense ratio and drawdown) and the Sharpe-ranked recommender demonstrate a screening method on simulated NAVs; they are not investment advice. The same pipeline could report VaR, CVaR, expense ratios and sector concentration on real NAV history, where any ranking would need to be recomputed and validated.",
    "Operationally, platforms and AMCs should address KYC pending rates across city tiers, expand B30 retail outreach, and refine SIP continuity alerts, because SIP dates are not monthly: 1,332 of 1,362 SIP investors (97.80%) exceed the 35-day gap threshold at a median gap of 64.69 days. Analytically, median |beta| of 0.02 means fund NAVs show near-zero beta to the indices, so benchmark mapping coverage must extend to all scheme categories and live AMFI NAV feeds must validate beta and alpha in production."
  ],
  "bullets": [
    "Integrate live AMFI NAV feeds and benchmark-aligned return series to validate beta and alpha in production pipelines.",
    "Capture scheduled SIP mandate dates to distinguish missed instalments from irregular transaction spacing.",
    "Address KYC pending rates across city tiers and expand B30 retail outreach.",
    "Extend benchmark mapping coverage to all scheme categories so beta and alpha rest on appropriate benchmarks.",
    "Publish the Power BI dashboard (dashboard/bluestock_mf_dashboard.pbix) to Power BI Service with scheduled refresh, and host the Streamlit app (dashboard/streamlit_app.py)."
  ],
  "callout": "The scorecard demonstrates a method rather than investment advice; simulated NAVs, median |beta| of 0.02 and synthetic transactions call for real data first.",
  "chart_captions": {}
}
```
