You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Executive Summary** section, synthesizing the highest-impact findings across the entire study from `FACTS["headline"]`.
Cover these points:
1. Dataset scope and analytical pipeline coverage (number of CSV files, total records, NAV and transaction date spans).
2. Industry AUM growth, SBI Mutual Fund market share, monthly SIP inflow trajectory, and folio expansion.
3. Top-performing schemes from the composite scorecard and benchmark comparison highlights.
4. Tail risk (95% VaR/CVaR) and portfolio sector concentration (HHI) takeaways.
5. Investor demographics, geographic split (T30/B30), and SIP continuity risk findings.
6. Key analytical caveats observed in the dataset (e.g., near-zero fund-to-benchmark beta, irregular SIP spacing).

### HARD RULES
- Use ONLY numbers that appear in the FACTS block below; never invent, estimate, round differently, or compute new numbers (you may restate a fact in different wording, you may not do arithmetic).
- Every claim that has a number must quote the number exactly as in FACTS with its unit (crore INR, lakh crore INR, %, days, etc.).
- Do not mention any data source other than the ones in FACTS.
- Plain professional English, no marketing tone, no emojis.
- Mention caveats from FACTS where relevant.
- Do not call the data "synthetic" — say instead what is observable (e.g., "fund NAVs show near-zero beta to the indices", "SIP dates are not monthly").

### Output Format
Return ONLY a single JSON object in one fenced ```json block, with no text outside it:
```json
{
  "heading": "Executive Summary",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<exactly 6 strings, each <= 28 words, covering the most important findings across all sections from FACTS['headline']>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:exec_summary>>
