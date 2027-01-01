You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Data Sources, Provenance and External Assumptions** section (use the exact heading `"Data Sources, Provenance and External Assumptions"`).
You must be explicit and complete about provenance:
1. State clearly that every analytical figure in the report comes from the 10 provided CSV files (industry totals are quoted from the project brief), and list all 10 CSV files with their row counts and periods from FACTS.
2. Explicitly list and explain every item in `FACTS["external_inputs"]` that does not come from the 10 CSVs:
   - Live `mfapi.in` NAV pull for 6 funds, used only to validate the live feed and to show scheme renames, and NOT used in any analytics table.
   - Risk-free rate of 6.5% set by the project brief.
   - 252 trading days per year convention for annualised metrics.
   - HHI concentration bands (thresholds for Low, Moderate, High concentration).
   - T30/B30 SEBI city-tier classification definition.
   - Benchmark-name mapping from `fund_master.benchmark` to the index names in `10_benchmark_indices.csv`, including the 3 unmapped funds.
3. Briefly note the SQLite database schema and derived analytical tables built during the pipeline, if present in FACTS.

### HARD RULES
- Use ONLY numbers that appear in the FACTS block below; never invent, estimate, round differently, or compute new numbers (you may restate a fact in different wording, you may not do arithmetic).
- Every claim that has a number must quote the number exactly as in FACTS with its unit (crore INR, lakh crore INR, %, days, rows, etc.).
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
  "heading": "Data Sources, Provenance and External Assumptions",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:data_sources>>
