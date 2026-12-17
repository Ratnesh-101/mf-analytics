FILE: dashboard/POWERBI_SPEC.md
````markdown
# BlueStock Mutual Funds — Power BI Desktop Build Specification

**Target deliverable:** `dashboard/bluestock_mf.pbix`  
**Theme deliverable:** `dashboard/bluestock_theme.json`  
**Primary report pages:** Market Overview, Fund Performance, Investor Insights, Risk & Holdings  
**Mode:** Import mode  
**Default source:** cleaned CSVs in `data/processed/`  
**Expected build time:** 90–120 minutes using CSV import

---

## 1. Prerequisites and Time Budget

### 1.1 Prerequisites

1. Install current 64-bit **Power BI Desktop** on Windows.
2. Run `python scripts/etl_pipeline.py` before starting. Confirm that:
   - `data/processed/` contains all CSVs listed in Section 2.
   - `data/db/bluestock_mf.db` exists if the SQLite alternative will be used.
3. Create the `dashboard/` folder if it does not already exist.
4. In Power BI Desktop, open **File → Options and settings → Options → Current File → Data Load** and disable:
   - **Auto date/time for new files**
   - **Autodetect new relationships after data is loaded**
   - **Automatically detect column types and headers for unstructured sources**
5. Use **English (United States)** as the locale when assigning numeric data types. This ensures that periods are interpreted as decimal separators.
6. Save the report as `dashboard/bluestock_mf.pbix` immediately after creating it, and save again after import, modeling, DAX, and report-page construction.

### 1.2 Time budget

| Stage | Experienced build | First build |
|---|---:|---:|
| Setup and CSV import | 15 min | 25 min |
| Power Query transformations | 15 min | 20 min |
| Date table, returns table, and relationships | 15 min | 20 min |
| Measures and formatting | 20 min | 25 min |
| Four report pages | 20 min | 25 min |
| Theme, bookmarks, tooltips, and QA | 5–10 min | 5–10 min |
| **Total** | **90–95 min** | **115–125 min** |

CSV import is the recommended path because it needs no ODBC driver. SQLite ODBC setup is optional and can increase setup time.

---

## 2. Data Import List

### 2.1 Recommended option: import cleaned CSVs

From the project root, use **Home → Get data → Text/CSV**. Import each file as a separate query, rename the query as shown, and use **Import** mode.

| Source file under `data/processed/` | Power Query name | Grain |
|---|---|---|
| `01_fund_master.csv` | `dim_fund` | One row per AMFI scheme |
| `02_nav_history.csv` | `fact_nav` | One row per scheme and NAV date |
| `03_aum_by_fund_house.csv` | `fact_aum` | One row per fund house and AUM snapshot |
| `04_monthly_sip_inflows.csv` | `fact_sip_inflows` | One industry SIP row per month |
| `05_category_inflows.csv` | `fact_category_inflows` | One row per month and category |
| `06_industry_folio_count.csv` | `fact_industry_folios` | One industry folio row per month |
| `07_scheme_performance.csv` | `fact_performance` | One row per scheme |
| `08_investor_transactions.csv` | `fact_transactions` | One row per investor transaction |
| `09_portfolio_holdings.csv` | `fact_holdings` | One holding per scheme and snapshot |
| `10_benchmark_indices.csv` | `fact_benchmark` | One index value per index and date |
| `fund_scorecard.csv` | `fund_scorecard` | One scored row per scheme |
| `var_cvar_report.csv` | `var_cvar_report` | One risk-report row per scheme |
| `sector_hhi.csv` | `sector_hhi` | One concentration-report row per scheme |
| `sip_continuity.csv` | `sip_continuity` | One row per SIP investor |

Import all fourteen queries before selecting **Close & Apply**. Do not aggregate, pivot, or merge the source tables.

### 2.2 Alternative option: SQLite warehouse through ODBC

Use this option only when a SQLite ODBC driver is already available.

1. Install a 64-bit SQLite ODBC driver matching the bitness of Power BI Desktop.
2. In **ODBC Data Sources (64-bit)**, create a System DSN named `BluestockMF`.
3. Point the DSN database path to `data/db/bluestock_mf.db` using its absolute path in the driver’s file-picker dialog.
4. In Power BI Desktop, choose **Home → Get data → ODBC**, select `BluestockMF`, and leave credentials blank.
5. Import these warehouse tables:
   - `dim_fund`
   - `fact_nav`
   - `fact_transactions`
   - `fact_performance`
   - `fact_aum`
   - `fact_sip_inflows`
   - `fact_category_inflows`
   - `fact_industry_folios`
   - `fact_holdings`
   - `fact_benchmark`
6. Also import the four computed CSVs because they are report inputs independent of the warehouse star schema:
   - `fund_scorecard.csv`
   - `var_cvar_report.csv`
   - `sector_hhi.csv`
   - `sip_continuity.csv`
7. Do not import the warehouse `dim_date`; build the report’s `DimDate` table using the DAX in Section 3.5.
8. Warehouse tables already contain `date_key`, and `fact_transactions` already contains `transaction_id`. Do not add either field a second time.
9. Still apply the `fact_nav[is_filled] = 0` filter and verify every data type listed below.

**Do not load both the CSV and SQLite versions of the same table.**

---

## 3. Power Query Transformations

### 3.1 Common steps for every CSV query

For each query:

1. Select **Use First Row as Headers** once.
2. Trim text fields without changing their displayed values.
3. Convert empty numeric strings to `null`. In particular, the first `fact_sip_inflows[yoy_growth_pct]` value can be blank; do not replace it with zero.
4. Assign the exact types in Section 3.3.
5. Retain all source column names except for the temporary date transformation described below.
6. Disable query load only for staging queries. All fourteen named report queries must load.

### 3.2 Convert ISO dates to integer `date_key`

The date-bearing source CSVs for `fact_nav`, `fact_aum`, `fact_sip_inflows`, `fact_category_inflows`, `fact_industry_folios`, `fact_transactions`, `fact_holdings`, and `fact_benchmark` contain one ISO `yyyy-mm-dd` date column, while the warehouse schema uses an integer `date_key`.

For each of those **CSV-based** queries:

1. Change the existing ISO date column to **Date**.
2. Rename it temporarily to `source_date`.
3. Choose **Add Column → Custom Column**, name the new column `date_key`, and use:

```powerquery
Number.FromText(Date.ToText([source_date], "yyyyMMdd"))
```

4. Set `date_key` to **Whole Number**.
5. Remove `source_date`.
6. Keep `date_key` in the final query; relationships use this integer, not a parsed text date.

For `08_investor_transactions.csv`, also choose **Add Column → Index Column → From 1**, rename the index `transaction_id`, and set it to Whole Number. This supplies the primary key present in the SQLite warehouse but absent from the transaction CSV sample.

Apply these additional transformations:

- **`fact_nav`:** after typing, filter `is_filled` to `0`. This retains observed trading-day NAVs and prevents forward-filled observations from appearing as zero daily returns.
- **`fact_transactions`:** keep `amount_inr` in rupees; conversion to crore occurs only in DAX.
- **All percentage-point source fields:** keep their stored scale. For example, `31.50` means `31.50%`; do not divide source columns by 100 in Power Query.

### 3.3 Exact final column types

| Query | Whole Number columns | Decimal Number columns | Date columns | Text columns |
|---|---|---|---|---|
| `dim_fund` | `amfi_code`, `min_sip_amount`, `min_lumpsum_amount` | `expense_ratio_pct`, `exit_load_pct` | `launch_date` | `fund_house`, `scheme_name`, `category`, `sub_category`, `plan`, `benchmark`, `fund_manager`, `risk_category`, `sebi_category_code` |
| `fact_nav` | `amfi_code`, `date_key`, `is_filled` | `nav` | None | None |
| `fact_aum` | `date_key`, `num_schemes` | `aum_lakh_crore`, `aum_crore` | None | `fund_house` |
| `fact_sip_inflows` | `date_key` | `sip_inflow_crore`, `active_sip_accounts_crore`, `new_sip_accounts_lakh`, `sip_aum_lakh_crore`, `yoy_growth_pct` | None | None |
| `fact_category_inflows` | `date_key` | `net_inflow_crore` | None | `category` |
| `fact_industry_folios` | `date_key` | `total_folios_crore`, `equity_folios_crore`, `debt_folios_crore`, `hybrid_folios_crore`, `others_folios_crore` | None | None |
| `fact_performance` | `amfi_code`, `morningstar_rating` | `return_1yr_pct`, `return_3yr_pct`, `return_5yr_pct`, `benchmark_3yr_pct`, `alpha`, `beta`, `sharpe_ratio`, `sortino_ratio`, `std_dev_ann_pct`, `max_drawdown_pct`, `aum_crore`, `expense_ratio_pct` | None | `risk_grade`, `expense_ratio_flag`, `anomaly_flags` |
| `fact_transactions` | `transaction_id`, `amfi_code`, `date_key` | `amount_inr`, `annual_income_lakh` | None | `investor_id`, `transaction_type`, `state`, `city`, `city_tier`, `age_group`, `gender`, `payment_mode`, `kyc_status` |
| `fact_holdings` | `holding_id`, `amfi_code`, `date_key` | `weight_pct`, `market_value_cr`, `current_price_inr` | None | `stock_symbol`, `stock_name`, `sector` |
| `fact_benchmark` | `date_key` | `close_value` | None | `index_name` |
| `fund_scorecard` | `rank`, `amfi_code`, `rank_3yr_return`, `rank_sharpe`, `rank_alpha`, `rank_expense`, `rank_drawdown` | `cagr_3yr_pct`, `sharpe`, `sortino`, `alpha_annual_pct`, `beta`, `expense_ratio_pct`, `max_drawdown_pct`, `score` | None | `scheme_name`, `fund_house`, `category` |
| `var_cvar_report` | `amfi_code`, `n_days`, `var_rank` | `var_95_pct`, `cvar_95_pct`, `var_99_pct`, `worst_day_pct` | None | `scheme_name`, `category` |
| `sector_hhi` | `amfi_code`, `n_sectors` | `top_sector_weight`, `hhi_sector`, `hhi_sector_norm`, `hhi_stock` | None | `scheme_name`, `top_sector`, `band` |
| `sip_continuity` | `n_sips`, `at_risk` | `avg_gap_days` | None | `investor_id` |

`at_risk` is a numeric 0/1 flag. Keep `avg_gap_days` as Decimal Number so that its average remains meaningful.

### 3.4 Build `fact_nav_returns` in Power Query

This query calculates previous observed NAV and daily return separately within each scheme.

1. In Power Query, right-click `fact_nav` and select **Reference**.
2. Rename the new query `fact_nav_returns`.
3. Open **Advanced Editor**, replace its entire contents with the following, and select **Done**:

```powerquery
let
    Source = fact_nav,
    KeepColumns = Table.SelectColumns(
        Source,
        {"amfi_code", "date_key", "nav"}
    ),
    SortInput = Table.Sort(
        KeepColumns,
        {{"amfi_code", Order.Ascending}, {"date_key", Order.Ascending}}
    ),
    Grouped = Table.Group(
        SortInput,
        {"amfi_code"},
        {
            {
                "ReturnRows",
                (fundTable as table) as table =>
                    let
                        SortFund = Table.Sort(
                            fundTable,
                            {{"date_key", Order.Ascending}}
                        ),
                        AddIndex = Table.AddIndexColumn(
                            SortFund,
                            "RowIndex",
                            0,
                            1,
                            Int64.Type
                        ),
                        AddPrevious = Table.AddColumn(
                            AddIndex,
                            "prev_nav",
                            each
                                if [RowIndex] = 0 then
                                    null
                                else
                                    Record.Field(
                                        SortFund{[RowIndex] - 1},
                                        "nav"
                                    ),
                            type number
                        ),
                        AddReturn = Table.AddColumn(
                            AddPrevious,
                            "daily_return",
                            each
                                if [prev_nav] = null or [prev_nav] = 0 then
                                    null
                                else
                                    [nav] / [prev_nav] - 1,
                            type number
                        ),
                        RemoveIndex = Table.RemoveColumns(
                            AddReturn,
                            {"RowIndex"}
                        )
                    in
                        RemoveIndex,
                type table
            }
        }
    ),
    CombineFunds = Table.Combine(Grouped[ReturnRows]),
    FinalTypes = Table.TransformColumnTypes(
        CombineFunds,
        {
            {"amfi_code", Int64.Type},
            {"date_key", Int64.Type},
            {"nav", type number},
            {"prev_nav", type number},
            {"daily_return", type number}
        }
    )
in
    FinalTypes
```

4. Ensure **Enable load** is selected for `fact_nav_returns`.
5. The first row for each scheme has null `prev_nav` and `daily_return`; this is correct.
6. `daily_return` is a decimal ratio, not a percentage-point value: `-0.0269` displays as `-2.69%`.

Select **Close & Apply** after confirming that no query shows an error.

### 3.5 Create and mark `DimDate`

In Power BI Desktop, select **Modeling → New table** and paste:

```DAX
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2022, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "date_key", VALUE ( FORMAT ( [Date], "yyyyMMdd" ) ),
    "full_date", [Date],
    "year", YEAR ( [Date] ),
    "quarter", "Q" & FORMAT ( [Date], "Q" ),
    "month", MONTH ( [Date] ),
    "month_name", FORMAT ( [Date], "mmmm" ),
    "year_month", FORMAT ( [Date], "yyyy-MM" ),
    "year_month_sort", VALUE ( FORMAT ( [Date], "yyyyMM" ) ),
    "day", DAY ( [Date] ),
    "day_of_week", WEEKDAY ( [Date], 2 ),
    "day_name", FORMAT ( [Date], "dddd" ),
    "is_weekend", IF ( WEEKDAY ( [Date], 2 ) >= 6, 1, 0 )
)
```

Then:

1. Set `DimDate[date_key]`, `year`, `month`, `year_month_sort`, `day`, `day_of_week`, and `is_weekend` to Whole Number.
2. Set `DimDate[full_date]` and the original `DimDate[Date]` to Date.
3. Select **Table tools → Mark as date table**, and choose `DimDate[full_date]`.
4. Select `month_name`, then **Sort by column → month**.
5. Select `year_month`, then **Sort by column → year_month_sort**.
6. Set `date_key`, `year`, `month`, `year_month_sort`, `day`, `day_of_week`, and `is_weekend` to **Don’t summarize**.
7. Hide the original `DimDate[Date]` column in Report view. Use `full_date` in visuals.

### 3.6 Add fund-level slicer columns

Add these calculated columns to `dim_fund`. They make Risk Grade and HHI Band slicers filter every fund-level fact table without bidirectional relationships.

```DAX
risk_grade =
LOOKUPVALUE (
    fact_performance[risk_grade],
    fact_performance[amfi_code], dim_fund[amfi_code]
)
```

```DAX
hhi_band =
LOOKUPVALUE (
    sector_hhi[band],
    sector_hhi[amfi_code], dim_fund[amfi_code]
)
```

Set both columns to Text. Do not rename or remove the original `dim_fund[risk_category]`.

---

## 4. Data Model and Relationships

### 4.1 Star-schema diagram

Every relationship below is **Active**, has **Single** cross-filter direction, and filters from the dimension to the fact table.

```mermaid
erDiagram
    dim_fund ||--o{ fact_nav : amfi_code
    dim_fund ||--o{ fact_nav_returns : amfi_code
    dim_fund ||--o{ fact_transactions : amfi_code
    dim_fund ||--o{ fact_performance : amfi_code
    dim_fund ||--o{ fact_holdings : amfi_code
    dim_fund ||--o{ fund_scorecard : amfi_code
    dim_fund ||--o{ var_cvar_report : amfi_code
    dim_fund ||--o{ sector_hhi : amfi_code

    DimDate ||--o{ fact_nav : date_key
    DimDate ||--o{ fact_nav_returns : date_key
    DimDate ||--o{ fact_transactions : date_key
    DimDate ||--o{ fact_aum : date_key
    DimDate ||--o{ fact_sip_inflows : date_key
    DimDate ||--o{ fact_category_inflows : date_key
    DimDate ||--o{ fact_industry_folios : date_key
    DimDate ||--o{ fact_holdings : date_key
    DimDate ||--o{ fact_benchmark : date_key
```

### 4.2 Relationship checklist

| One side | Many side | Cardinality | Direction |
|---|---|---|---|
| `dim_fund[amfi_code]` | `fact_nav[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `fact_nav_returns[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `fact_transactions[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `fact_performance[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `fact_holdings[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `fund_scorecard[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `var_cvar_report[amfi_code]` | 1:* | Single |
| `dim_fund[amfi_code]` | `sector_hhi[amfi_code]` | 1:* | Single |
| `DimDate[date_key]` | `fact_nav[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_nav_returns[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_transactions[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_aum[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_sip_inflows[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_category_inflows[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_industry_folios[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_holdings[date_key]` | 1:* | Single |
| `DimDate[date_key]` | `fact_benchmark[date_key]` | 1:* | Single |

Additional rules:

- Keep `sip_continuity` disconnected. It has one row per SIP investor and supplies an all-investor continuity KPI.
- Do not relate `fact_aum[fund_house]` directly to `dim_fund[fund_house]`; fund house is not unique in `dim_fund`.
- Do not relate `dim_fund[benchmark]` to `fact_benchmark[index_name]`; use a single-select Index Name slicer for benchmark comparison.
- Do not create relationships on `scheme_name`, `category`, `date`, or text-formatted dates.
- Hide foreign keys, `transaction_id`, `holding_id`, `prev_nav`, and other technical fields from Report view after relationships work.
- Set key columns and year fields to **Don’t summarize**.

---

## 5. Measures

### 5.1 Measure-table setup and scaling convention

1. Choose **Home → Enter data**.
2. Create one column named `Value`, enter one row containing `1`, and name the table `_Measures`.
3. Load it and hide `Value`.
4. After creating each measure, set **Home table** to `_Measures`.
5. Use display folders:
   - `Industry & Market`
   - `Performance & Risk`
   - `Investor Insights`
   - `Helpers`
6. Create each statement below as a separate measure. Copy the measure name, equals sign, and expression into the formula bar.

**Scaling convention:** source columns ending in `_pct` are stored as percentage points. Measures formatted as Power BI percentages therefore divide their averages by 100. NAV returns, AUM shares, folio shares, and other calculated ratios are already decimal ratios and must not be divided by 100 again.

### 5.2 Industry and market measures

```DAX
Latest Snapshot Date Key =
CALCULATE (
    MAX ( fact_aum[date_key] ),
    ALLSELECTED ( DimDate ),
    REMOVEFILTERS ( fact_aum[fund_house] )
)
```

```DAX
Latest Snapshot Date =
VAR SnapshotKey = [Latest Snapshot Date Key]
RETURN
    LOOKUPVALUE (
        DimDate[full_date],
        DimDate[date_key], SnapshotKey
    )
```

```DAX
Total Industry AUM (Lakh Cr) =
VAR SnapshotKey = [Latest Snapshot Date Key]
RETURN
    CALCULATE (
        SUM ( fact_aum[aum_lakh_crore] ),
        REMOVEFILTERS ( DimDate ),
        REMOVEFILTERS ( fact_aum[fund_house] ),
        fact_aum[date_key] = SnapshotKey
    )
```

```DAX
AUM at Period End (Lakh Cr) =
VAR SnapshotKey =
    CALCULATE (
        MAX ( fact_aum[date_key] ),
        REMOVEFILTERS ( fact_aum[fund_house] )
    )
RETURN
    CALCULATE (
        SUM ( fact_aum[aum_lakh_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_aum[date_key] = SnapshotKey
    )
```

```DAX
SBI AUM (Lakh Cr) =
VAR SnapshotKey = [Latest Snapshot Date Key]
RETURN
    CALCULATE (
        SUM ( fact_aum[aum_lakh_crore] ),
        REMOVEFILTERS ( DimDate ),
        REMOVEFILTERS ( fact_aum[fund_house] ),
        fact_aum[date_key] = SnapshotKey,
        fact_aum[fund_house] = "SBI Mutual Fund"
    )
```

```DAX
SBI AUM Share % =
DIVIDE (
    [SBI AUM (Lakh Cr)],
    [Total Industry AUM (Lakh Cr)]
)
```

```DAX
Total Monthly SIP (Cr) =
SUM ( fact_sip_inflows[sip_inflow_crore] )
```

```DAX
Latest Monthly SIP (Cr) =
VAR MonthKey =
    CALCULATE (
        MAX ( fact_sip_inflows[date_key] ),
        ALLSELECTED ( DimDate )
    )
RETURN
    CALCULATE (
        MAX ( fact_sip_inflows[sip_inflow_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_sip_inflows[date_key] = MonthKey
    )
```

```DAX
SIP ATH (Cr) =
MAX ( fact_sip_inflows[sip_inflow_crore] )
```

```DAX
SIP ATH Reference (Cr) =
CALCULATE (
    MAX ( fact_sip_inflows[sip_inflow_crore] ),
    REMOVEFILTERS ( DimDate )
)
```

```DAX
SIP ATH Date =
VAR AthValue = [SIP ATH Reference (Cr)]
VAR AthKey =
    MAXX (
        FILTER (
            ALL ( fact_sip_inflows ),
            fact_sip_inflows[sip_inflow_crore] = AthValue
        ),
        fact_sip_inflows[date_key]
    )
RETURN
    LOOKUPVALUE (
        DimDate[full_date],
        DimDate[date_key], AthKey
    )
```

```DAX
SIP YoY Growth % =
DIVIDE (
    AVERAGE ( fact_sip_inflows[yoy_growth_pct] ),
    100
)
```

```DAX
SIP Growth Since Jan 2022 % =
VAR BaseValue =
    CALCULATE (
        MAX ( fact_sip_inflows[sip_inflow_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_sip_inflows[date_key] = 20220101
    )
VAR EndKey =
    CALCULATE (
        MAX ( fact_sip_inflows[date_key] ),
        REMOVEFILTERS ( DimDate )
    )
VAR EndValue =
    CALCULATE (
        MAX ( fact_sip_inflows[sip_inflow_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_sip_inflows[date_key] = EndKey
    )
RETURN
    DIVIDE ( EndValue - BaseValue, BaseValue )
```

```DAX
Total Folios (Cr) =
SUM ( fact_industry_folios[total_folios_crore] )
```

```DAX
Latest Total Folios (Cr) =
VAR LastKey =
    CALCULATE (
        MAX ( fact_industry_folios[date_key] ),
        ALLSELECTED ( DimDate )
    )
RETURN
    CALCULATE (
        MAX ( fact_industry_folios[total_folios_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_industry_folios[date_key] = LastKey
    )
```

```DAX
Folio Growth Multiple =
VAR FirstKey =
    CALCULATE (
        MIN ( fact_industry_folios[date_key] ),
        ALLSELECTED ( DimDate )
    )
VAR LastKey =
    CALCULATE (
        MAX ( fact_industry_folios[date_key] ),
        ALLSELECTED ( DimDate )
    )
VAR FirstValue =
    CALCULATE (
        MAX ( fact_industry_folios[total_folios_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_industry_folios[date_key] = FirstKey
    )
VAR LastValue =
    CALCULATE (
        MAX ( fact_industry_folios[total_folios_crore] ),
        REMOVEFILTERS ( DimDate ),
        fact_industry_folios[date_key] = LastKey
    )
RETURN
    DIVIDE ( LastValue, FirstValue )
```

```DAX
Equity Folio Share % =
DIVIDE (
    SUM ( fact_industry_folios[equity_folios_crore] ),
    SUM ( fact_industry_folios[total_folios_crore] )
)
```

```DAX
Latest Equity Folio Share % =
VAR LastKey =
    CALCULATE (
        MAX ( fact_industry_folios[date_key] ),
        ALLSELECTED ( DimDate )
    )
RETURN
    CALCULATE (
        [Equity Folio Share %],
        REMOVEFILTERS ( DimDate ),
        fact_industry_folios[date_key] = LastKey
    )
```

```DAX
Equity Folios (Cr) =
SUM ( fact_industry_folios[equity_folios_crore] )
```

```DAX
Debt Folios (Cr) =
SUM ( fact_industry_folios[debt_folios_crore] )
```

```DAX
Hybrid Folios (Cr) =
SUM ( fact_industry_folios[hybrid_folios_crore] )
```

```DAX
Others Folios (Cr) =
SUM ( fact_industry_folios[others_folios_crore] )
```

```DAX
Net Category Inflow (Cr) =
SUM ( fact_category_inflows[net_inflow_crore] )
```

### 5.3 Performance and risk measures

```DAX
Average 3Y CAGR % =
DIVIDE (
    AVERAGE ( fund_scorecard[cagr_3yr_pct] ),
    100
)
```

```DAX
Top Scorecard Score =
MAX ( fund_scorecard[score] )
```

```DAX
Top Scorecard Fund =
CONCATENATEX (
    TOPN ( 1, fund_scorecard, fund_scorecard[rank], ASC ),
    fund_scorecard[scheme_name],
    ", "
)
```

```DAX
Reported Sharpe Ratio =
AVERAGE ( fact_performance[sharpe_ratio] )
```

```DAX
Daily Return =
AVERAGE ( fact_nav_returns[daily_return] )
```

```DAX
Sharpe Ratio (Rf=6.5%) =
VAR DailyRf = POWER ( 1.065, 1 / 252 ) - 1
VAR MeanDailyReturn =
    AVERAGE ( fact_nav_returns[daily_return] )
VAR DailyDeviation =
    STDEV.S ( fact_nav_returns[daily_return] )
RETURN
    IF (
        NOT ISBLANK ( DailyDeviation ) && DailyDeviation > 0,
        DIVIDE (
            ( MeanDailyReturn - DailyRf ) * 252,
            DailyDeviation * SQRT ( 252 )
        ),
        BLANK ()
    )
```

```DAX
Fund CAGR (Dynamic Date Range) =
VAR FirstKey =
    CALCULATE (
        MIN ( fact_nav[date_key] ),
        fact_nav[nav] > 0
    )
VAR LastKey =
    CALCULATE (
        MAX ( fact_nav[date_key] ),
        fact_nav[nav] > 0
    )
VAR FirstDate =
    LOOKUPVALUE (
        DimDate[full_date],
        DimDate[date_key], FirstKey
    )
VAR LastDate =
    LOOKUPVALUE (
        DimDate[full_date],
        DimDate[date_key], LastKey
    )
VAR StartNAV =
    CALCULATE (
        MAX ( fact_nav[nav] ),
        REMOVEFILTERS ( DimDate ),
        fact_nav[date_key] = FirstKey
    )
VAR EndNAV =
    CALCULATE (
        MAX ( fact_nav[nav] ),
        REMOVEFILTERS ( DimDate ),
        fact_nav[date_key] = LastKey
    )
VAR ElapsedDays =
    IF (
        NOT ISBLANK ( FirstKey )
            && NOT ISBLANK ( LastKey )
            && LastKey > FirstKey,
        DATEDIFF ( FirstDate, LastDate, DAY )
    )
VAR ElapsedYears =
    DIVIDE ( ElapsedDays, 365.25 )
RETURN
    IF (
        HASONEVALUE ( dim_fund[amfi_code] )
            && StartNAV > 0
            && ElapsedYears > 0,
        POWER (
            DIVIDE ( EndNAV, StartNAV ),
            DIVIDE ( 1, ElapsedYears )
        ) - 1,
        BLANK ()
    )
```

```DAX
Rebased NAV (Start=100) =
VAR BaseDateKey =
    CALCULATE (
        MIN ( fact_nav[date_key] ),
        ALLSELECTED ( DimDate )
    )
VAR BaseNAV =
    CALCULATE (
        MAX ( fact_nav[nav] ),
        REMOVEFILTERS ( DimDate ),
        fact_nav[date_key] = BaseDateKey
    )
VAR CurrentNAV =
    MAX ( fact_nav[nav] )
RETURN
    IF (
        HASONEVALUE ( dim_fund[amfi_code] ) && BaseNAV > 0,
        DIVIDE ( CurrentNAV, BaseNAV ) * 100,
        BLANK ()
    )
```

```DAX
Rebased Benchmark (Start=100) =
VAR BaseDateKey =
    CALCULATE (
        MIN ( fact_benchmark[date_key] ),
        ALLSELECTED ( DimDate )
    )
VAR BaseClose =
    CALCULATE (
        MAX ( fact_benchmark[close_value] ),
        REMOVEFILTERS ( DimDate ),
        fact_benchmark[date_key] = BaseDateKey
    )
VAR CurrentClose =
    MAX ( fact_benchmark[close_value] )
RETURN
    IF (
        HASONEVALUE ( fact_benchmark[index_name] ) && BaseClose > 0,
        DIVIDE ( CurrentClose, BaseClose ) * 100,
        BLANK ()
    )
```

```DAX
95% Daily VaR =
PERCENTILE.INC (
    fact_nav_returns[daily_return],
    0.05
)
```

```DAX
95% Daily CVaR =
VAR VaRCutoff = [95% Daily VaR]
RETURN
    IF (
        NOT ISBLANK ( VaRCutoff ),
        AVERAGEX (
            FILTER (
                fact_nav_returns,
                fact_nav_returns[daily_return] <= VaRCutoff
            ),
            fact_nav_returns[daily_return]
        ),
        BLANK ()
    )
```

```DAX
99% Daily VaR =
PERCENTILE.INC (
    fact_nav_returns[daily_return],
    0.01
)
```

`95% Daily VaR` is the fifth-percentile daily return and `99% Daily VaR` is the first-percentile daily return. They retain their negative sign.

```DAX
Max Drawdown % =
VAR NavSeries =
    FILTER (
        SELECTCOLUMNS (
            fact_nav,
            "DateKey", fact_nav[date_key],
            "NAV", fact_nav[nav]
        ),
        [NAV] > 0
    )
VAR Drawdowns =
    ADDCOLUMNS (
        NavSeries,
        "Drawdown",
            VAR RowDateKey = [DateKey]
            VAR PeakNAV =
                MAXX (
                    FILTER (
                        NavSeries,
                        [DateKey] <= RowDateKey
                    ),
                    [NAV]
                )
            RETURN
                DIVIDE ( [NAV], PeakNAV ) - 1
    )
RETURN
    IF (
        HASONEVALUE ( dim_fund[amfi_code] ),
        MINX ( Drawdowns, [Drawdown] ),
        BLANK ()
    )
```

```DAX
NAV Drawdown % =
VAR CurrentDateKey =
    MAX ( fact_nav[date_key] )
VAR CurrentNAV =
    MAX ( fact_nav[nav] )
VAR SeriesToDate =
    FILTER (
        CALCULATETABLE (
            SELECTCOLUMNS (
                fact_nav,
                "DateKey", fact_nav[date_key],
                "NAV", fact_nav[nav]
            ),
            ALLSELECTED ( DimDate )
        ),
        [NAV] > 0
            && [DateKey] <= CurrentDateKey
    )
VAR PeakNAV =
    MAXX ( SeriesToDate, [NAV] )
RETURN
    IF (
        HASONEVALUE ( dim_fund[amfi_code] )
            && CurrentNAV > 0
            && PeakNAV > 0,
        DIVIDE ( CurrentNAV, PeakNAV ) - 1,
        BLANK ()
    )
```

```DAX
Average Expense Ratio % =
DIVIDE (
    AVERAGE ( fact_performance[expense_ratio_pct] ),
    100
)
```

```DAX
Annualised Volatility % =
DIVIDE (
    AVERAGE ( fact_performance[std_dev_ann_pct] ),
    100
)
```

```DAX
Fund AUM (Cr) =
AVERAGE ( fact_performance[aum_crore] )
```

```DAX
Reported 95% Daily VaR =
DIVIDE (
    AVERAGE ( var_cvar_report[var_95_pct] ),
    100
)
```

```DAX
Reported 95% Daily CVaR =
DIVIDE (
    AVERAGE ( var_cvar_report[cvar_95_pct] ),
    100
)
```

```DAX
Sector HHI (Normalised) =
AVERAGE ( sector_hhi[hhi_sector_norm] )
```

The dynamic VaR, CVaR, Sharpe, CAGR, and drawdown measures respond to the selected funds and dates. The `Reported` risk measures reproduce the precomputed CSV report and are the authoritative values for the report-level QA checks.

### 5.4 Investor measures

```DAX
Transaction Count =
COUNTROWS ( fact_transactions )
```

```DAX
Total Transaction Value (Cr) =
DIVIDE (
    SUM ( fact_transactions[amount_inr] ),
    10000000
)
```

```DAX
Net Invested (Cr) =
VAR PurchaseAmount =
    CALCULATE (
        SUM ( fact_transactions[amount_inr] ),
        fact_transactions[transaction_type] IN { "SIP", "Lumpsum" }
    )
VAR RedemptionAmount =
    CALCULATE (
        SUM ( fact_transactions[amount_inr] ),
        fact_transactions[transaction_type] = "Redemption"
    )
RETURN
    DIVIDE (
        PurchaseAmount - RedemptionAmount,
        10000000
    )
```

```DAX
SIP Transaction Value (Cr) =
CALCULATE (
    [Total Transaction Value (Cr)],
    fact_transactions[transaction_type] = "SIP"
)
```

```DAX
Unique Investors =
DISTINCTCOUNT ( fact_transactions[investor_id] )
```

```DAX
SIP Avg Ticket (INR) =
CALCULATE (
    AVERAGE ( fact_transactions[amount_inr] ),
    fact_transactions[transaction_type] = "SIP"
)
```

```DAX
T30 Share % =
VAR AllRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[city_tier] )
    )
VAR TierRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[city_tier] ),
        fact_transactions[city_tier] = "T30"
    )
RETURN
    DIVIDE ( TierRows, AllRows )
```

```DAX
B30 Share % =
VAR AllRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[city_tier] )
    )
VAR TierRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[city_tier] ),
        fact_transactions[city_tier] = "B30"
    )
RETURN
    DIVIDE ( TierRows, AllRows )
```

```DAX
KYC Verified % =
VAR AllRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[kyc_status] )
    )
VAR VerifiedRows =
    CALCULATE (
        COUNTROWS ( fact_transactions ),
        REMOVEFILTERS ( fact_transactions[kyc_status] ),
        fact_transactions[kyc_status] = "Verified"
    )
RETURN
    DIVIDE ( VerifiedRows, AllRows )
```

```DAX
SIP Investors =
DISTINCTCOUNT ( sip_continuity[investor_id] )
```

```DAX
SIP Investors At Risk =
CALCULATE (
    [SIP Investors],
    sip_continuity[at_risk] = 1
)
```

```DAX
SIP-at-Risk % =
DIVIDE (
    [SIP Investors At Risk],
    [SIP Investors]
)
```

```DAX
Redemption Share % =
VAR AllValue =
    CALCULATE (
        SUM ( fact_transactions[amount_inr] ),
        REMOVEFILTERS ( fact_transactions[transaction_type] )
    )
VAR RedemptionValue =
    CALCULATE (
        SUM ( fact_transactions[amount_inr] ),
        REMOVEFILTERS ( fact_transactions[transaction_type] ),
        fact_transactions[transaction_type] = "Redemption"
    )
RETURN
    DIVIDE ( RedemptionValue, AllValue )
```

### 5.5 Measure formatting

| Measures | Format |
|---|---|
| AUM lakh-crore, folio-crore, score, HHI, Sharpe, rebased-index measures | `#,##0.00` |
| SIP crore measures, category inflow, transaction/net invested crore | `#,##0.00` |
| `SBI AUM Share %`, `SIP YoY Growth %`, `Latest Equity Folio Share %`, `Equity Folio Share %`, all return/risk percentage measures, `Average Expense Ratio %`, `Annualised Volatility %`, investor percentage measures | `0.00%` |
| `Daily Return` | `0.0000%` |
| `Folio Growth Multiple` | `0.00"x"` |
| `SIP Growth Since Jan 2022 %` | `+0.00%;-0.00%;0.00%` |
| Investor and transaction counts | `#,##0` |
| `SIP Avg Ticket (INR)` | `₹ #,##0` |
| `Latest Snapshot Date`, `SIP ATH Date` | `yyyy-mm-dd` |
| `Latest Snapshot Date Key` | Whole Number; place in `Helpers` and hide |

When displaying raw percentage-point columns such as `fund_scorecard[cagr_3yr_pct]` or `var_cvar_report[var_95_pct]` directly, leave them as Decimal Number and use the custom format `0.00"%"`. Do not apply Power BI Percentage formatting to those raw columns.

---

## 6. Report Construction

### 6.1 Global layout and formatting

For each page:

- Set **Canvas settings → Type** to **16:9**.
- Use a 32-pixel page title in Navy, with a compact subtitle describing the unit of measurement.
- Reserve the top 70 pixels for slicers, the next 90 pixels for KPI cards, and the remaining canvas for charts.
- Use white visual backgrounds, Light Grey page background, Navy titles, Teal primary series, and Red for losses or warning series.
- Set visual titles to 12–14 points, axis labels to 9–10 points, and KPI callouts to 28–36 points.
- Turn off visual headers except where users need drill-through or focus mode.
- Rename every visual in the Selection pane using the names below.
- Use thousands separators and two decimals for the QA values.

### 6.2 Page 1 — Market Overview

Rename the page `Market Overview`.

#### Slicers

| Selection-pane name | Field | Configuration |
|---|---|---|
| `P1_Slicer_Year` | `DimDate[year]` | Dropdown, multi-select, Select All enabled |
| `P1_Slicer_FundHouse` | `fact_aum[fund_house]` | Dropdown, multi-select, search enabled |
| `P1_Slicer_Category` | `fact_category_inflows[category]` | Dropdown, multi-select, search enabled |

The Fund House slicer affects AUM visuals. The Category slicer affects category inflows. There is intentionally no fund-house relationship to industry SIP or folio totals.

#### KPI cards

| Selection-pane name | Value | Title |
|---|---|---|
| `P1_KPI_LatestDate` | `[Latest Snapshot Date]` | Latest AUM snapshot |
| `P1_KPI_IndustryAUM` | `[Total Industry AUM (Lakh Cr)]` | Industry AUM — lakh crore INR |
| `P1_KPI_SBIAUM` | `[SBI AUM (Lakh Cr)]` | SBI AUM — lakh crore INR |
| `P1_KPI_SBIShare` | `[SBI AUM Share %]` | SBI AUM share |
| `P1_KPI_SIPATH` | `[SIP ATH (Cr)]` | Monthly SIP ATH — crore INR |
| `P1_KPI_Folios` | `[Latest Total Folios (Cr)]` | Latest industry folios — crore |
| `P1_KPI_EquityShare` | `[Latest Equity Folio Share %]` | Latest equity folio share |

#### Main visuals

| Selection-pane name and type | Field wells | Required configuration |
|---|---|---|
| `P1_AUM_FundHouse_Year` — Clustered column chart | Axis: `DimDate[year]`; Legend: `fact_aum[fund_house]`; Values: `[AUM at Period End (Lakh Cr)]` | Filter Fund House to Top 10 by `[AUM at Period End (Lakh Cr)]`; sort Year ascending; title **AUM by Fund House and Year — period end**; data labels off; Teal/Navy palette |
| `P1_SIP_Trend_ATH` — Line chart | X-axis: `DimDate[year_month]`; Y-axis: `[Total Monthly SIP (Cr)]`, `[SIP ATH Reference (Cr)]`; Tooltips: `[SIP YoY Growth %]`, `[SIP ATH Date]` | Sort `year_month` ascending; SIP line Teal, 3 px; ATH line Red, dashed, 1.5 px; markers off; title **Monthly SIP Inflow and All-Time High** |
| `P1_Folio_Split` — Stacked area chart | X-axis: `DimDate[year_month]`; Y-axis: `[Equity Folios (Cr)]`, `[Debt Folios (Cr)]`, `[Hybrid Folios (Cr)]`, `[Others Folios (Cr)]`; Tooltips: `[Total Folios (Cr)]`, `[Equity Folio Share %]` | Equity Teal, Debt Navy, Hybrid Slate, Others Amber; title **Folio Growth and Equity/Debt Split**; Y-axis label **Folios — crore** |
| `P1_Category_Inflow_Heatmap` — Matrix | Rows: `fact_category_inflows[category]`; Columns: `DimDate[year_month]`; Values: `[Net Category Inflow (Cr)]` | Turn off stepped layout; conditional background with minimum Red `#C0392B`, center White `#FFFFFF` at 0, maximum Teal `#1B9AAA`; title **Net Category Inflows — crore INR** |

Add `[SIP Growth Since Jan 2022 %]` to the SIP chart’s tooltip or a small adjacent card. It represents total growth from January 2022 to the latest month, not the source’s one-year `yoy_growth_pct` field.

### 6.3 Page 2 — Fund Performance

Rename the page `Fund Performance`.

#### Slicers

| Selection-pane name | Field | Configuration |
|---|---|---|
| `P2_Slicer_Category` | `dim_fund[category]` | Dropdown, multi-select |
| `P2_Slicer_FundHouse` | `dim_fund[fund_house]` | Dropdown, multi-select, search enabled |
| `P2_Slicer_RiskGrade` | `dim_fund[risk_grade]` | Dropdown, multi-select |
| `P2_Slicer_DateRange` | `DimDate[full_date]` | Between date slicer |
| `P2_Slicer_Scheme` | `dim_fund[scheme_name]` | Dropdown, single-select, search enabled |
| `P2_Slicer_Index` | `fact_benchmark[index_name]` | Dropdown, single-select |

For the rebased comparison, select one scheme and the index corresponding to its benchmark. The two rebased measures intentionally return blank when their required single selection is absent.

#### Visuals

| Selection-pane name and type | Field wells | Required configuration |
|---|---|---|
| `P2_Scorecard_Table` — Table | Columns: `dim_fund[amfi_code]`, `dim_fund[scheme_name]`, `fund_scorecard[fund_house]`, `fund_scorecard[category]`, `fund_scorecard[rank]`, `fund_scorecard[cagr_3yr_pct]`, `fund_scorecard[sharpe]`, `fund_scorecard[sortino]`, `fund_scorecard[alpha_annual_pct]`, `fund_scorecard[beta]`, `fund_scorecard[expense_ratio_pct]`, `fund_scorecard[max_drawdown_pct]`, `fund_scorecard[score]` | Sort Rank ascending; use Teal data bars on Score; raw percentage-point columns use `0.00"%"`; title **Fund Scorecard**; keep AMFI code narrow but available for drill-through |
| `P2_Rebased_NAV_Benchmark` — Line chart | X-axis: `DimDate[full_date]`; Y-axis: `[Rebased NAV (Start=100)]`, `[Rebased Benchmark (Start=100)]`; Tooltips: `[Fund CAGR (Dynamic Date Range)]` | NAV Teal, benchmark Navy; continuous date axis; title **Rebased NAV vs Benchmark — Start = 100** |
| `P2_CAGR_Sharpe_Scatter` — Scatter chart | Details: `dim_fund[scheme_name]`; Legend: `dim_fund[category]`; X-axis: `[Reported Sharpe Ratio]`; Y-axis: `[Average 3Y CAGR %]`; Size: `[Fund AUM (Cr)]`; Tooltips: `dim_fund[amfi_code]`, `[Top Scorecard Score]` | Add average X and Y reference lines; title **3Y CAGR vs Reported Sharpe**; X-axis is not a percentage |
| `P2_Drawdown_Area` — Area chart | X-axis: `DimDate[full_date]`; Y-axis: `[NAV Drawdown %]`; Tooltips: `[Max Drawdown %]` | Select one Scheme Name; area Teal at 20% opacity, line Navy; title **NAV Drawdown — selected scheme**; negative values remain below zero |
| `P2_Expense_Return_Scatter` — Scatter chart | Details: `dim_fund[scheme_name]`; Legend: `dim_fund[category]`; X-axis: `[Average Expense Ratio %]`; Y-axis: `[Average 3Y CAGR %]`; Size: `[Fund AUM (Cr)]` | Add average reference lines; title **Expense Ratio vs 3Y CAGR**; format both axes as percentages |

Add small cards for `[Top Scorecard Score]`, `[Average 3Y CAGR %]`, `[Sharpe Ratio (Rf=6.5%)]`, and `[Max Drawdown %]`. Dynamic Sharpe, CAGR, and drawdown respond to the date range and selected scheme; scorecard and reported performance fields are fixed analytics outputs.

### 6.4 Page 3 — Investor Insights

Rename the page `Investor Insights`.

#### Slicers

| Selection-pane name | Field | Configuration |
|---|---|---|
| `P3_Slicer_AgeGroup` | `fact_transactions[age_group]` | Dropdown, multi-select |
| `P3_Slicer_State` | `fact_transactions[state]` | Dropdown, multi-select, search enabled |
| `P3_Slicer_CityTier` | `fact_transactions[city_tier]` | Dropdown, multi-select |
| `P3_Slicer_TransactionType` | `fact_transactions[transaction_type]` | Dropdown, multi-select |
| `P3_Slicer_DateRange` | `DimDate[full_date]` | Between date slicer |

#### KPI cards

Use `[Total Transaction Value (Cr)]`, `[Net Invested (Cr)]`, `[Unique Investors]`, `[SIP Avg Ticket (INR)]`, `[KYC Verified %]`, and `[SIP-at-Risk %]`.

Name the at-risk card `P3_KPI_SIPAtRisk_AllInvestors` and title it **SIP-at-Risk — all SIP investors**. Because `sip_continuity` is disconnected, use **Format → Edit interactions** and set every transaction slicer’s interaction with this card to **None**. This makes its portfolio-wide scope explicit.

#### Main visuals

| Selection-pane name and type | Field wells | Required configuration |
|---|---|---|
| `P3_Age_Gender_StackedBar` — Stacked bar chart | Y-axis: `fact_transactions[age_group]`; X-axis: `[Unique Investors]`; Legend: `fact_transactions[gender]`; Tooltips: `[Total Transaction Value (Cr)]` | Sort Age Group ascending; Teal/Navy legend; title **Unique Investors by Age and Gender** |
| `P3_SIP_By_State` — Clustered bar chart | Y-axis: `fact_transactions[state]`; X-axis: `[SIP Transaction Value (Cr)]` | Top 15 states by SIP Transaction Value; sort descending; data labels on; title **SIP Value by State — crore INR** |
| `P3_T30_B30_Donut` — Donut chart | Legend: `fact_transactions[city_tier]`; Values: `[Transaction Count]`; Tooltips: `[T30 Share %]`, `[B30 Share %]` | Detail labels: category and percent of total; T30 Teal, B30 Navy; title **Transaction Share — T30 vs B30** |
| `P3_Payment_Mode_Bar` — Clustered bar chart | Y-axis: `fact_transactions[payment_mode]`; X-axis: `[Total Transaction Value (Cr)]`; Legend: `fact_transactions[transaction_type]` | Sort total value descending; title **Transaction Value by Payment Mode** |
| `P3_KYC_Gauge` — Gauge | Value: `[KYC Verified %]`; Minimum: `0`; Maximum: `1`; Target: `1` | Format value as `0.00%`; title **KYC Verified Transactions** |
| `P3_Age_Cohort_Matrix` — Matrix | Rows: `fact_transactions[age_group]`; Columns: `DimDate[year_month]`; Values: `[Net Invested (Cr)]`; Tooltips: `[Unique Investors]`, `[Total Transaction Value (Cr)]` | Conditional background Red–White–Teal with White centered at 0; title **Age-Cohort Net Investment Activity — crore INR** |

### 6.5 Page 4 — Risk & Holdings

Rename the page `Risk & Holdings`.

#### Slicers

| Selection-pane name | Field | Configuration |
|---|---|---|
| `P4_Slicer_Category` | `dim_fund[category]` | Dropdown, multi-select |
| `P4_Slicer_RiskGrade` | `dim_fund[risk_grade]` | Dropdown, multi-select |
| `P4_Slicer_Band` | `dim_fund[hhi_band]` | Dropdown, multi-select |
| `P4_Slicer_Scheme` | `dim_fund[scheme_name]` | Dropdown, single-select, search enabled |

#### Main visuals

| Selection-pane name and type | Field wells | Required configuration |
|---|---|---|
| `P4_VaR_CVaR_Bar` — Clustered bar chart | Y-axis: `var_cvar_report[scheme_name]`; X-axis: `[Reported 95% Daily VaR]`, `[Reported 95% Daily CVaR]`; Tooltips: `var_cvar_report[var_99_pct]`, `var_cvar_report[worst_day_pct]`, `var_cvar_report[n_days]` | Filter Scheme Name to Bottom 10 by `var_cvar_report[var_95_pct]`; sort Reported VaR ascending; VaR Teal, CVaR Red; title **Steepest Daily 95% VaR and CVaR** |
| `P4_Sector_HHI_Bar` — Clustered bar chart | Y-axis: `sector_hhi[scheme_name]`; X-axis: `[Sector HHI (Normalised)]`; Tooltips: `sector_hhi[n_sectors]`, `sector_hhi[top_sector]`, `sector_hhi[top_sector_weight]`, `sector_hhi[hhi_sector]`, `sector_hhi[hhi_stock]`, `sector_hhi[band]` | Top 15 schemes by normalised HHI; sort descending; X-axis 0–1; title **Sector Concentration — Normalised HHI** |
| `P4_Top_Holdings_Table` — Table | Columns: `fact_holdings[stock_symbol]`, `fact_holdings[stock_name]`, `fact_holdings[sector]`, `fact_holdings[weight_pct]`, `fact_holdings[market_value_cr]`, `fact_holdings[current_price_inr]`, `DimDate[full_date]` | Visual-level filter `fact_holdings[date_key]` to Top 1 by its Maximum; filter Stock Symbol to Top 10 by Sum of `weight_pct`; sort weight descending; weight uses `0.00"%"`; title **Top 10 Holdings — Latest Available Date** |
| `P4_Risk_Return_Quadrant` — Scatter chart | Details: `dim_fund[scheme_name]`; Legend: `dim_fund[risk_grade]`; X-axis: `[Annualised Volatility %]`; Y-axis: `[Average 3Y CAGR %]`; Size: `[Fund AUM (Cr)]`; Tooltips: `[Reported Sharpe Ratio]`, `fact_performance[beta]`, `fact_performance[max_drawdown_pct]` | Add average X and Y lines to create quadrants; title **Risk–Return Quadrant**; format both axes as percentages |

The VaR/CVaR, HHI, and reported performance visuals use their precomputed analytic snapshots. Date filtering is therefore applied only to the holdings table and is not required for the imported risk-report QA values.

---

## 7. Bookmarks, Drill-Through, and Tooltips

### 7.1 Clear-all-filters bookmark

1. On every main page, clear slicer selections, clear visual-level ad hoc filters added during testing, and remove drill filters.
2. Open **View → Bookmarks**.
3. With `Market Overview` visible, select **Add bookmark** and rename it `00_Clear All Filters`.
4. In bookmark options:
   - Enable **Data**.
   - Enable **Display**.
   - Select **All visuals**.
   - Disable current-page navigation if the installed Power BI version exposes that option.
5. Insert a button on all four main pages:
   - Text: **Clear filters**
   - Fill: Navy
   - Text: White
   - Action: **Bookmark → 00_Clear All Filters**
6. Test it after selecting several slicers on different pages.

### 7.2 Reset-view bookmark

1. Return charts to their default sort and drill state, collapse the Filters pane, and show the intended default page layout.
2. Add a bookmark named `01_Reset View`.
3. Disable **Data** so that this bookmark does not change filters.
4. Enable **Display** and select **All visuals**.
5. Add a **Reset view** button beside **Clear filters** on each main page, using Teal fill and White text.

### 7.3 Fund Detail drill-through page

1. Add a page named `Fund Detail`.
2. Drag `dim_fund[amfi_code]` to **Drill through filters** and enable **Keep all filters**.
3. Add:
   - Multi-row card: `scheme_name`, `fund_house`, `category`, `sub_category`, `plan`, `benchmark`, `risk_category`, `risk_grade`, `fund_manager`.
   - Cards: `[Average 3Y CAGR %]`, `[Reported Sharpe Ratio]`, `[Average Expense Ratio %]`, `[Fund CAGR (Dynamic Date Range)]`, `[Max Drawdown %]`.
   - Line chart: `DimDate[full_date]` on X and `[Rebased NAV (Start=100)]` on Y.
   - Holdings table using the same fields and latest-date rule as `P4_Top_Holdings_Table`.
4. Add the automatically positioned **Back** button and set its action to **Back**.
5. Hide the page from normal page navigation.
6. Test by right-clicking a row or bubble containing `dim_fund[amfi_code]` in the scorecard or performance scatter, then selecting **Drill through → Fund Detail**.

### 7.4 Fund Detail tooltip page

1. Add a page named `Fund Detail Tooltip`.
2. Under **Page information**, set **Page type → Tooltip**.
3. Under **Canvas settings**, set **Type → Tooltip**.
4. Add `dim_fund[scheme_name]` and `dim_fund[amfi_code]` to the tooltip fields.
5. Place these visuals on the tooltip canvas:
   - Multi-row card: `scheme_name`, `fund_house`, `category`, `risk_grade`.
   - Card: `[Average 3Y CAGR %]`.
   - Card: `[Reported Sharpe Ratio]`.
   - Card: `[Average Expense Ratio %]`.
   - Card: `[Reported 95% Daily VaR]`.
6. Use a White background, Navy labels, Teal callouts, and no chart legends.
7. On the scorecard and scatter visuals, open **Format → General → Tooltips**, set **Type → Report page**, and select `Fund Detail Tooltip`.
8. Hide the tooltip page from normal navigation after testing.

---

## 8. Power BI Theme JSON

Save the following as `dashboard/bluestock_theme.json`, using UTF-8 encoding. Then select **View → Themes → Browse for themes** and import it.

```json
{
  "name": "Bluestock Navy Teal",
  "dataColors": [
    "#1B9AAA",
    "#1F2A44",
    "#5D6D7E",
    "#C0392B",
    "#5AA9E6",
    "#7FC8A9",
    "#F2C14E",
    "#8E7DBE"
  ],
  "background": "#F3F5F8",
  "foreground": "#1F2A44",
  "tableAccent": "#1B9AAA",
  "good": "#1B9AAA",
  "neutral": "#F2C14E",
  "bad": "#C0392B",
  "maximum": "#1B9AAA",
  "center": "#F2C14E",
  "minimum": "#C0392B",
  "null": "#D9DEE7",
  "textClasses": {
    "title": {
      "fontFace": "Segoe UI Semibold",
      "fontSize": 14,
      "color": "#1F2A44"
    },
    "header": {
      "fontFace": "Segoe UI Semibold",
      "fontSize": 12,
      "color": "#1F2A44"
    },
    "callout": {
      "fontFace": "Segoe UI Semibold",
      "fontSize": 36,
      "color": "#1F2A44"
    },
    "label": {
      "fontFace": "Segoe UI",
      "fontSize": 10,
      "color": "#5D6D7E"
    }
  },
  "visualStyles": {
    "*": {
      "*": {
        "title": [
          {
            "show": true,
            "fontColor": "#1F2A44",
            "textSize": 12,
            "fontFamily": "Segoe UI Semibold"
          }
        ],
        "background": [
          {
            "show": true,
            "color": "#FFFFFF",
            "transparency": 0
          }
        ]
      }
    },
    "page": {
      "*": {
        "background": [
          {
            "color": "#F3F5F8",
            "transparency": 0
          }
        ]
      }
    }
  }
}
```

Palette usage:

| Role | Hex |
|---|---|
| Navy — titles, important secondary series | `#1F2A44` |
| Teal — primary series and positive values | `#1B9AAA` |
| Light Grey — page background | `#F3F5F8` |
| Red — losses, drawdowns, negative extremes | `#C0392B` |
| Slate — secondary labels | `#5D6D7E` |
| Border/null Grey | `#D9DEE7` |
| White — visual background and heatmap midpoint | `#FFFFFF` |
| Amber — neutral warning or fourth folio component | `#F2C14E` |

---

## 9. QA Verification Checklist

### 9.1 Preparation

1. Refresh all queries and wait for the refresh to finish without errors.
2. Apply `00_Clear All Filters`.
3. Confirm that Year, Category, Fund House, Risk Grade, Scheme, State, and other slicers are not restricting the test.
4. Use the number formats in Section 5.5.
5. Unless a row below specifies an exact date filter, use the complete dataset.

### 9.2 Structural checks

- [ ] `fact_nav` contains only `is_filled = 0` rows.
- [ ] `fact_nav_returns[daily_return]` is null only for the first observation of a scheme or an invalid previous NAV.
- [ ] `DimDate` spans 2022-01-01 through 2026-12-31 and is marked as a date table using `full_date`.
- [ ] All seventeen relationships in Section 4.2 are active and single-direction.
- [ ] There are no many-to-many or bidirectional relationships.
- [ ] `sip_continuity` is disconnected and its KPI is labeled as an all-SIP-investor measure.
- [ ] AUM visuals use `aum_lakh_crore` for lakh-crore reporting, not `aum_crore`.
- [ ] Percentage-point source fields are not accidentally multiplied by 100 a second time.

### 9.3 Exact data-value checks

| Check | Measure or filter operation | Expected result |
|---|---|---|
| Latest AUM snapshot | Card: `[Latest Snapshot Date]` | `2025-12-31` |
| Industry AUM | Card: `[Total Industry AUM (Lakh Cr)]` | `62.74` lakh crore INR |
| SBI AUM | Card: `[SBI AUM (Lakh Cr)]` | `12.50` lakh crore INR |
| SBI share | Card: `[SBI AUM Share %]` | `19.92%`; calculation is `12.50 / 62.74` |
| SIP all-time high | Cards: `[SIP ATH (Cr)]`, `[SIP ATH Date]` | `31,002.00` crore INR on `2025-12-01` |
| SIP starting value | Filter `fact_sip_inflows[date_key]` to `20220101`; inspect `sip_inflow_crore` | `11,517` crore INR on `2022-01-01` |
| SIP total growth | Card: `[SIP Growth Since Jan 2022 %]` | `+169.18%`; calculation is `31,002 / 11,517 - 1` |
| Starting industry folios | Filter `DimDate[full_date]` to `2022-01-01`; card: `[Total Folios (Cr)]` | `13.26` crore |
| Ending industry folios | Filter `DimDate[full_date]` to `2025-12-01`; card: `[Total Folios (Cr)]` | `26.12` crore |
| Folio growth multiple | Clear date filter; card: `[Folio Growth Multiple]` | `1.97x`; unrounded calculation uses `26.12 / 13.26` |
| Latest equity folio share | Clear filters; card: `[Latest Equity Folio Share %]` | `69.98%` |
| Scorecard leader | Filter `fund_scorecard[rank]` to `1`; inspect table | `Mirae Asset Large Cap Fund - Regular - Growth` |
| Scorecard leader metrics | Same Rank 1 row | Score `84.75`, 3Y CAGR `31.50%`, Sharpe `1.45` |
| Steepest reported 95% daily VaR | Sort `var_cvar_report[var_95_pct]` ascending and inspect first row | `SBI Small Cap Fund - Direct Plan - Growth` |
| Steepest VaR/CVaR values | Same first row | VaR `-2.69%`, CVaR `-3.24%` |
| Transaction rows | Card: `[Transaction Count]` | `32,778` |
| Unique investors | Card: `[Unique Investors]` | `5,000` |
| Total transaction value | Card: `[Total Transaction Value (Cr)]` | `352.16` crore INR |
| KYC verified transactions | Card: `[KYC Verified %]` | `91.97%` |
| T30 transaction share | Card: `[T30 Share %]` | `66.26%` |
| SIP investor coverage | Cards: `[SIP Investors]`, `[SIP Investors At Risk]` | `1,362` SIP investors and `1,332` at risk |
| SIP continuity risk | Card: `[SIP-at-Risk %]` | `97.80%`; calculation is `1,332 / 1,362`, with at-risk meaning average SIP gap greater than 35 days |

### 9.4 Visual and interaction checks

- [ ] The SIP line peaks at `31,002.00`, and the Red ATH reference line remains flat at that level.
- [ ] The AUM chart uses period-end values rather than summing quarterly AUM snapshots.
- [ ] The category-inflow matrix shows negative values in Red and positive values in Teal.
- [ ] Selecting one scheme and one index causes both rebased lines to start at 100.
- [ ] The drawdown area remains at or below zero and responds to the selected scheme and date range.
- [ ] The T30/B30 donut is based on transaction count, not transaction value.
- [ ] The SIP-at-risk card remains at `97.80%` under transaction slicer changes because its scope is all SIP investors.
- [ ] VaR/CVaR bars use the precomputed report values, so the SBI Small Cap row shows `-2.69%` and `-3.24%`.
- [ ] Top Holdings displays only the latest available holdings date for the current filter context.
- [ ] Report-page tooltips open on the scorecard and scatter visuals.
- [ ] Fund Detail drill-through preserves source filters and its Back button returns to the source page.
- [ ] `Clear filters` restores the QA baseline, while `Reset view` preserves the user’s filters.
- [ ] All four main pages remain readable at 16:9 without overlapping visual titles or truncated KPI values.

After all checks pass, select **File → Save**, and confirm that the final artifact is exactly `dashboard/bluestock_mf.pbix`.
````
