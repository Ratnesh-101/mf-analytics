```json
{
  "heading": "Conclusions and Recommended Next Steps",
  "paragraphs": [
    "The analysis spans 10 CSVs with 87,533 raw rows covering 40 schemes from 2022-01-03 to 2026-05-29, plus 32,778 transactions. Industry growth is substantial: monthly SIPs hit 31,002.00 crore INR in 2025-12-01, up +169.18%, while folios grew 1.97x to 26.12 crore, with 69.98% in equity. SBI Mutual Fund holds 12.50 lakh crore INR, 19.92% of the 62.74 lakh crore INR industry total on 2025-12-31.",
    "At the scheme level, Mirae Asset Large Cap Fund - Regular - Growth tops the scorecard at #1, with a score of 84.75/100, a 3-yr CAGR of 31.50%, and a Sharpe ratio of 1.45. Risk is unevenly distributed: SBI Small Cap Fund - Direct Plan - Growth carries the steepest 95% daily VaR at -2.69% and CVaR at -3.24%, and sector HHI ranges from 1240.20 to 2967.69 across schemes.",
    "For investors, the practical implication is to align risk appetite with the Sharpe-ranked scorecard rather than chase headline returns, sizing positions against each scheme's VaR and CVaR profile. Expense ratios and sector concentration both warrant ongoing monitoring, since concentration varies widely across the 40 schemes analysed and both shape realised, risk-adjusted outcomes.",
    "Operationally, platforms and AMCs should address KYC pending rates across city tiers, expand B30 retail outreach, and refine SIP continuity alerts, because SIP dates are not monthly: 1,332 of 1,362 SIP investors (97.80%) exceed the 35-day gap threshold at a median gap of 64.69 days. Analytically, median |beta| of 0.02 means fund NAVs show near-zero beta to the indices, so benchmark mapping coverage must extend to all scheme categories and live AMFI NAV feeds must validate beta and alpha in production."
  ],
  "bullets": [
    "Integrate live AMFI NAV feeds and benchmark-aligned return series to validate beta and alpha in production pipelines.",
    "Capture scheduled SIP mandate dates to distinguish missed instalments from irregular transaction spacing.",
    "Address KYC pending rates across city tiers and expand B30 retail outreach.",
    "Extend benchmark mapping coverage to all scheme categories so beta and alpha rest on appropriate benchmarks.",
    "Deploy an interactive screening dashboard backed by the SQLite star schema."
  ],
  "callout": "The industry's SIP-led expansion is strong and the fund scorecard is decision-useful, but median |beta| of 0.02 and non-monthly SIP dates require stronger benchmark and mandate data first.",
  "chart_captions": {}
}
```
