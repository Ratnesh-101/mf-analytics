You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Fund Performance and Scorecard Analysis** section, evaluating scheme returns, risk-adjusted metrics, and composite rankings.
Cover these points:
1. Composite scorecard methodology using weights 30% (3-year CAGR), 25% (Sharpe ratio), 20% (annualised alpha), 15% (expense ratio), and 10% (max drawdown).
2. Top-ranked schemes, their composite scores, 3-year CAGR, Sharpe/Sortino ratios, and expense ratios.
3. Risk-return trade-off and alpha vs benchmark observations (noting near-zero beta/R-squared where present in FACTS).
4. Tracking error range across schemes and comparison of computed scorecard metrics against reported `07_scheme_performance.csv` metrics (Spearman correlations and Morningstar ratings for top-10 vs bottom-10).

### HARD RULES
- Use ONLY numbers that appear in the FACTS block below; never invent, estimate, round differently, or compute new numbers (you may restate a fact in different wording, you may not do arithmetic).
- Every claim that has a number must quote the number exactly as in FACTS with its unit (crore INR, lakh crore INR, %, days, etc.).
- Do not mention any data source other than the ones in FACTS.
- Plain professional English, no marketing tone, no emojis.
- Mention caveats from FACTS where relevant.
- The project brief states NAVs are anchored to real values and simulated forward, and investor transactions are synthetically generated; say so plainly wherever provenance is discussed.
- AUM totals and shares cover only the 10 tracked fund houses in the AUM file; never call them industry figures. Industry totals come only from the project brief.
- Label index returns as "in the supplied dataset" and do not link them causally to AUM growth.
- Fund rankings demonstrate the method and are not investment advice.

### Output Format
Return ONLY a single JSON object in one fenced ```json block, with no text outside it:
```json
{
  "heading": "Fund Performance and Scorecard Analysis",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:performance>>
