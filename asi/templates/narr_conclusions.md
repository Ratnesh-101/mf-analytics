You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Conclusions and Recommended Next Steps** section, bringing together analytical findings and practical recommendations.
Cover these points:
1. Summary of core industry and fund-level takeaways (AUM/SIP growth, top-ranked funds, risk concentration).
2. Investor-facing implications: aligning risk appetite with Sharpe-ranked schemes and monitoring expense ratios and sector concentration.
3. Platform and AMC operational next steps: addressing KYC pending rates, B30 penetration, and refining SIP continuity alerts beyond simple gap thresholds.
4. Analytical next steps: improving benchmark mapping coverage and validating live NAV feeds in production pipelines.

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
  "heading": "Conclusions and Recommended Next Steps",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:conclusions>>
