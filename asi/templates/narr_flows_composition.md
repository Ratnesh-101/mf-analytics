You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Category Flows and Portfolio Composition** section, analysing where investor capital flows by fund category and how scheme portfolios are allocated.
Cover these points:
1. Net inflows across mutual fund categories over the observed months, highlighting the highest-inflow and lowest-inflow categories.
2. Portfolio holdings snapshot scale (total holdings rows, distinct stocks, distinct sectors).
3. Sector allocation concentration, led by the top sector by weight.
4. Top individual stocks by total market value, number of funds holding them, and top-10 stock share of total portfolio market value.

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
  "heading": "Category Flows and Portfolio Composition",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:flows_composition>>
