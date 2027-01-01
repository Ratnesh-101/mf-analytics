You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Market and Industry Trends** section, examining AUM expansion, AMC leadership, SIP inflow growth, and folio penetration.
Cover these points:
1. AUM growth across the 10 tracked fund houses from earliest to latest snapshot date, including fund-house AUM CAGR and leadership.
2. SBI Mutual Fund's AUM and market share in the latest snapshot.
3. Monthly SIP inflows from start to end of the period, peak SIP month and amount, active SIP accounts, and SIP AUM.
4. Industry folio count expansion (total folios growth multiple) and the split across equity, debt, hybrid, and other folios.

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
  "heading": "Market and Industry Trends",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:market_trends>>
