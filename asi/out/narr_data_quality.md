```json
{
  "heading": "Data Quality and Cleaning",
  "paragraphs": [
    "The cleaning pipeline processed 10 CSV datasets covering fund master records, NAV history, AUM by fund house, monthly SIP inflows, category flows, folio counts, scheme performance, investor transactions, portfolio holdings, and benchmark indices. In total, 87,533 raw rows entered the pipeline and 105,853 cleaned rows were written, with 0 total validation failures. The row-count increase is confined to 02_nav_history.csv, which expanded from 46,000 raw rows to 64,320 cleaned rows; every other file kept identical raw and cleaned counts.",
    "Null scans found no missing values in any dataset except 04_monthly_sip_inflows.csv, where yoy_growth_pct held 12 nulls before cleaning and retains 12 nulls after cleaning. These are the 12 initial months of the series, an expected pattern because year-over-year growth is undefined until a full prior year exists, and they were retained rather than imputed. Date-column parsing checks across all temporal fields also passed without error.",
    "A calendar forward-fill was applied to 02_nav_history.csv to close gaps in the NAV time series. The operation preserved all 46,000 original rows, added 18,320 filled rows by carrying the last observed NAV forward, and produced 64,320 final rows. An is_filled flag marks the 18,320 carried-forward rows so they can be distinguished from observed values, and nulls in the file remained none before and after the fill.",
    "Cross-file referential integrity was confirmed by reconciling AMFI scheme codes: 01_fund_master.csv contains 40 unique AMFI codes and 02_nav_history.csv contains 40 unique AMFI codes, with no duplicates or unmatched codes. Duplicate-key checks and out-of-range flags across all datasets raised no violations, and column names and types survived cleaning without schema drift. These results align with the 0 total validation failures recorded for the project."
  ],
  "bullets": [
    "Intake totaled 87,533 raw rows; output totaled 105,853 cleaned rows; validation failures totaled 0 across the 10 CSV files.",
    "Only 04_monthly_sip_inflows.csv showed nulls: 12 in yoy_growth_pct before cleaning, 12 retained after, matching the 12 initial months.",
    "NAV forward-fill on 02_nav_history.csv: 46,000 original rows, 18,320 filled rows, 64,320 final rows, filled rows flagged is_filled.",
    "AMFI codes reconcile across files: 40 unique in 01_fund_master.csv and 40 unique in 02_nav_history.csv, with no duplicates.",
    "Date parsing, duplicate keys, and out-of-range checks all passed, consistent with 0 total validation failures and intact schemas."
  ],
  "callout": "With 0 validation failures across 87,533 raw rows, cleaning was limited to the NAV forward-fill (18,320 rows) and retention of 12 expected yoy_growth_pct nulls.",
  "chart_captions": {}
}
```
