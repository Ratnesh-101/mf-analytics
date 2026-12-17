```json
[
  {
    "title": "Mutual fund analytics across 40 funds and 32778 transactions",
    "bullets": [
      "Analytical scope covers 40 funds and 32778 investor transactions.",
      "Data foundation: 10 CSV datasets consolidated into 11 SQLite tables.",
      "Modules span trends, risk, scorecards, benchmarks, and a risk-appetite recommender.",
      "Headline scale: 87533 raw rows processed end to end."
    ],
    "notes": "Open by framing the capstone: 40 funds and 32778 transactions analyzed through an 11-table SQLite pipeline. State that the deck runs from data quality through risk-appetite recommendations."
  },
  {
    "title": "Agenda: from 10 CSVs to 11 tables across 40 funds",
    "bullets": [
      "Pipeline to quality: how 10 CSVs become 11 tables.",
      "Industry context: AUM, SIP inflows, folios, category flows, and investors.",
      "Fund analytics: scorecard, benchmarks, VaR/CVaR, rolling Sharpe, and concentration.",
      "Decisions: cohorts, risk-appetite recommendations, caveats, and conclusions."
    ],
    "notes": "Signpost the narrative arc from data engineering to investor recommendations. Remind the audience that every module draws on the same 10 CSV datasets, 11 tables, and 40 funds."
  },
  {
    "title": "87533 raw rows flow into an 11-table SQLite schema",
    "bullets": [
      "Ingestion: 10 CSV datasets enter the pipeline.",
      "Storage: an 11-table SQLite schema structures funds, NAVs, flows, and investors.",
      "Output: 105853 cleaned rows ready for analysis.",
      "Modules: trends, flows, investors, scorecard, benchmarks, risk, concentration, cohorts, recommender."
    ],
    "notes": "Walk the layers from 10 CSV sources through the 11-table schema to the analytical modules. The pipeline lands 87533 raw rows and serves 105853 cleaned rows to the modules."
  },
  {
    "title": "Validation reports 0 failures across 87533 raw rows",
    "bullets": [
      "Validation suite reports 0 failures on the cleaned tables.",
      "87533 raw rows pass through quality gates.",
      "NAV forward-fill contributes 18320 filled observations.",
      "Forward-fill smoothing is revisited as a caveat later."
    ],
    "notes": "Stress that the validation suite returned 0 failures, supporting confidence in the cleaned tables. Note that 18320 NAV observations were forward-filled, and preview the later caveat on their smoothing effect."
  },
  {
    "title": "SBI MF holds 19.92% of a 62.74 lakh crore INR industry",
    "bullets": [
      "Industry AUM stands at 62.74 lakh crore INR.",
      "SBI MF manages 12.5 lakh crore INR, a 19.92% share.",
      "SIP inflows peak at 31002.0 crore INR, up 169.18%.",
      "Folios have multiplied 1.97 times, signalling broadening participation."
    ],
    "notes": "Set the market context with 62.74 lakh crore INR total AUM and SBI MF at 12.5 lakh crore INR. Connect the 169.18% SIP growth and the 1.97 times folio multiple to widening retail participation."
  },
  {
    "title": "Liquid leads category inflows at 451275.0 crore INR",
    "bullets": [
      "Category net inflows are tracked across 12 months.",
      "Liquid leads with 451275.0 crore INR in net inflows.",
      "ELSS trails with 6080.0 crore INR in net inflows.",
      "The top 10 stocks hold 42.38% of portfolios."
    ],
    "notes": "Contrast Liquid at 451275.0 crore INR with ELSS at 6080.0 crore INR over the 12-month window. Point out that the top 10 stocks at 42.38% foreshadow the concentration analysis."
  },
  {
    "title": "5000 investors drive 32778 transactions; age 26-35 dominates",
    "bullets": [
      "32778 transactions come from 5000 unique investors.",
      "Age group 26-35 leads participation at 41.07%.",
      "Madhya Pradesh tops SIP contribution at 2.07 crore INR.",
      "KYC remains pending for 8.03% of investors."
    ],
    "notes": "Profile the base: 5000 unique investors generating 32778 transactions, led by the 26-35 group at 41.07%. Highlight Madhya Pradesh at 2.07 crore INR in SIP contribution and the 8.03% pending KYC. City-tier and payment-mode views complete the channel picture."
  },
  {
    "title": "Mirae Asset Large Cap leads with an 84.75 composite score",
    "bullets": [
      "Weighted composite scores the 40-fund universe on performance and risk.",
      "Top scheme: Mirae Asset Large Cap Fund - Regular - Growth.",
      "It posts an 84.75 score and 31.5% 3-year CAGR.",
      "Its Sharpe ratio reaches 1.45."
    ],
    "notes": "Describe the weighted composite scorecard before revealing the leader. Mirae Asset Large Cap Fund - Regular - Growth tops at 84.75, supported by 31.5% 3-year CAGR and a Sharpe of 1.45."
  },
  {
    "title": "45.95% of mapped funds beat their own benchmarks",
    "bullets": [
      "37 of 40 funds map to benchmark indices.",
      "17 mapped funds beat their own benchmark, a 45.95% beat rate.",
      "Tracking error spans 18.8% to 23.98%.",
      "3 funds remain unmapped and sit outside this test."
    ],
    "notes": "Cover the benchmark module: 37 funds mapped, with 17 beating their own benchmarks for a 45.95% beat rate. The tracking-error band of 18.8% to 23.98% is wide, which sets up the beta caveat later."
  },
  {
    "title": "Worst tail: -2.69% daily VaR, -3.24% CVaR at 95%",
    "bullets": [
      "SBI Small Cap Fund - Direct Plan - Growth carries the worst tail.",
      "Its 95% daily VaR is -2.69%.",
      "Its 95% daily CVaR deepens to -3.24%.",
      "Rolling Sharpe is tracked over a 90-day window."
    ],
    "notes": "Use the worst tail to explain VaR versus CVaR: -2.69% and -3.24% for SBI Small Cap Fund - Direct Plan - Growth. Then show how the 90-day rolling Sharpe reveals time-varying risk-adjusted performance."
  },
  {
    "title": "Sector HHI spans 1240.2 to 2967.69 across 34 funds",
    "bullets": [
      "Sector HHI is computed for 34 funds.",
      "Axis Bluechip Fund - Regular - Growth is most concentrated at HHI 2967.69.",
      "UTI Mid Cap Fund - Regular - Growth is least concentrated at HHI 1240.2.",
      "Top 10 stock holdings account for 42.38% of portfolios."
    ],
    "notes": "Define the HHI bands briefly, then contrast Axis Bluechip at 2967.69 with UTI Mid Cap at 1240.2 across 34 funds. Tie the 42.38% top-10 stock share to stock-specific exposure."
  },
  {
    "title": "97.8% of SIP investors flagged at risk by gap analysis",
    "bullets": [
      "The 2024 cohort counts 4803 investors.",
      "1362 investors run SIPs in the sample.",
      "97.8% of SIP investors fall into the at-risk band.",
      "Median gap between instalments runs 64.69 days."
    ],
    "notes": "Explain annual and half-year cohorting, with 2024 holding 4803 investors. Among 1362 SIP investors, 97.8% are flagged at risk under the gap threshold, with a median instalment gap of 64.69 days; note the at-risk share is sensitive to that threshold."
  },
  {
    "title": "6.5% risk-free rate anchors the risk-appetite recommender",
    "bullets": [
      "Sharpe rankings apply a 6.5% risk-free rate.",
      "Low appetite: ICICI Pru Liquid Fund - Regular - Growth.",
      "Moderate appetite: Mirae Asset Large Cap Fund - Regular - Growth.",
      "High appetite: Mirae Asset Tax Saver Fund - Regular - Growth."
    ],
    "notes": "Explain the Low, Moderate, and High risk-appetite mapping and the Sharpe-based ranking at a 6.5% risk-free rate. Present the top-ranked pick for each appetite band."
  },
  {
    "title": "Median absolute beta of 0.02 tempers benchmark conclusions",
    "bullets": [
      "NAV history spans only 4.4 years.",
      "Fund NAVs show near-zero beta; median absolute beta is 0.02.",
      "SIP dates are not monthly; the median gap is 64.69 days.",
      "Forward-fill covers 18320 NAVs; 3 funds remain unmapped."
    ],
    "notes": "Be transparent about what is observable: 4.4 years of NAVs, a 0.02 median absolute beta, non-monthly SIP spacing, 18320 forward-filled NAVs, and 3 unmapped funds. Add that AUM history provides 9 snapshots and category flows span 12 months."
  },
  {
    "title": "Takeaways: 19.92% SBI share, 31002.0 crore INR SIP peak",
    "bullets": [
      "Folios have multiplied 1.97 times across the industry.",
      "SIP inflows peak at 31002.0 crore INR.",
      "SBI MF commands a 19.92% industry share.",
      "Next steps: extend NAV history, complete benchmark mapping, refine SIP thresholds."
    ],
    "notes": "Close on scale and stickiness: a 1.97 times folio multiple and a 31002.0 crore INR SIP peak, with SBI MF at a 19.92% share. Recommend extending the NAV window, mapping the remaining funds, and refining SIP continuity thresholds."
  }
]
```
