You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Fund Recommender** section, explaining the risk-appetite mapping and presenting the top scheme picks per profile.
Cover these points:
1. Mapping from the three user risk appetites (`Low`, `Moderate`, `High`) to the five dataset `risk_grade` levels (`Low` -> `Low`; `Moderate` -> `Moderate`, `Moderately High`; `High` -> `High`, `Very High`).
2. Ranking criterion: computed Sharpe ratio (using the 6.5% risk-free rate) across schemes in the eligible risk grades.
3. Top recommended schemes for each risk appetite (`Low`, `Moderate`, `High`), quoting their Sharpe ratio, 3-year CAGR, expense ratio, and max drawdown from FACTS.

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
  "heading": "Fund Recommender",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:recommender>>
