You are a financial data analyst writing one section of a final project report on Indian mutual fund analytics for a university/industry capstone.

### Section Purpose & Coverage
Write the **Benchmark Comparison and Tracking Error** section, comparing scheme performance against all 7 market benchmarks and each fund's own mapped benchmark.
Cover these points:
1. Performance summary of all 7 benchmark indices in `10_benchmark_indices.csv`: 3-year return, CAGR, annualised volatility, and max drawdown.
2. Fund-vs-own-benchmark comparison using the mapping from `fund_master.benchmark` to `index_name` (and noting the 3 unmapped funds).
3. Share of funds whose 3-year CAGR exceeds their mapped benchmark's CAGR, broken down by benchmark group.
4. Top-5 schemes by tracking error and what tracking error reveals alongside near-zero beta.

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
  "heading": "Benchmark Comparison and Tracking Error",
  "paragraphs": ["<2-4 strings, each 40-90 words>"],
  "bullets": ["<3-5 strings, each <= 28 words>"],
  "callout": "<one sentence <= 30 words, the most important takeaway>",
  "chart_captions": {"<chart key from FACTS>": "<caption <= 25 words>"}
}
```
Include `chart_captions` ONLY for chart keys listed under `FACTS["charts"]` (use `{}` if `FACTS["charts"]` is empty or absent).

### FACTS
<<FACTS:benchmarks>>
