```json
{
  "heading": "Fund Recommender",
  "paragraphs": [
    "The recommender narrows the scheme universe by risk appetite before any ranking occurs. The three user risk appetites map onto the five dataset risk grades as follows: Low maps to Low; Moderate maps to Moderate and Moderately High; High maps to High and Very High. Only schemes whose risk grade falls within the mapped set are eligible for that profile, keeping every recommendation inside the investor's declared tolerance.",
    "Within each eligible set, schemes are ranked by full-period annualised Sharpe ratio of trading-day returns with a zero risk-free rate, so these values differ from the 6.5% risk-free Sharpe in the scorecard. For the Low appetite, ICICI Pru Liquid Fund - Regular - Growth ranks first (Sharpe 13.66, 3-year CAGR 7.06%, expense ratio 0.74%, max drawdown -2.62%), ahead of Kotak Liquid Fund - Regular - Growth (Sharpe 12.57, CAGR 6.56%, expense ratio 0.6%, max drawdown -3.81%) and ABSL Liquid Fund - Regular - Growth (Sharpe 12.02, CAGR 6.08%, expense ratio 0.79%, max drawdown -3.66%). Liquid-fund Sharpe ratios are very high because daily volatility is close to zero.",
    "The Moderate appetite draws on the Moderate and Moderately High grades. Mirae Asset Large Cap Fund - Regular - Growth ranks first (Sharpe 1.91, 3-year CAGR 31.5%, expense ratio 1.46%, max drawdown -17.07%), followed by Kotak Flexicap Fund - Regular - Growth (Sharpe 1.72, CAGR 25.41%, expense ratio 1.45%, max drawdown -19.5%) and SBI Bluechip Fund - Regular Plan - Growth (Sharpe 1.68, CAGR 28.19%, expense ratio 1.54%, max drawdown -21.7%). Drawdowns run deeper here than in the Low profile.",
    "Within the High appetite, all three picks carry the High grade rather than Very High. Mirae Asset Tax Saver Fund - Regular - Growth leads (Sharpe 1.6, 3-year CAGR 23.39%, expense ratio 1.6%, max drawdown -22.62%), ahead of ICICI Pru Midcap Fund - Regular - Growth (Sharpe 1.52, CAGR 29.65%, expense ratio 1.36%, max drawdown -21.84%) and DSP Midcap Fund - Regular - Growth (Sharpe 1.5, CAGR 23.89%, expense ratio 1.61%, max drawdown -26.99%). Drawdowns in these tables are the reported figures from 07_scheme_performance.csv."
  ],
  "bullets": [
    "Low appetite: only the Low grade qualifies; ICICI Pru Liquid Fund - Regular - Growth leads with Sharpe 13.66.",
    "Moderate appetite: Moderate and Moderately High grades qualify; Mirae Asset Large Cap Fund - Regular - Growth leads with Sharpe 1.91.",
    "High appetite: High and Very High grades qualify; Mirae Asset Tax Saver Fund - Regular - Growth leads with Sharpe 1.6.",
    "Top-pick reported max drawdown deepens across profiles: -2.62% (Low), -17.07% (Moderate), and -22.62% (High)."
  ],
  "callout": "Ranking eligible grades by Sharpe (Rf = 0) demonstrates the recommender method on simulated NAVs; these picks are not investment advice.",
  "chart_captions": {}
}
```
