You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Investor Behaviour and SIP Continuity** section, analysing investor cohorts, SIP spacing/continuity risk, and demographic transaction patterns.
Cover these points:
1. Investor cohorts grouped by first-transaction date (both annual and half-year cohorts: investor counts, transaction volume, average SIP amount, total invested).
2. SIP continuity analysis: eligible SIP investors, median gap in days, at-risk share at the default threshold, and sensitivity across 35, 45, 60, 75, and 90-day thresholds.
3. Observable transaction spacing caveat (SIP dates are not strictly monthly, which drives elevated gap-based at-risk counts).
4. Payment-mode, KYC status, and annual income observations across investor segments from FACTS.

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
  "heading": "Investor Behaviour and SIP Continuity",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:behaviour>>
