-- 1. Top 5 funds by AUM
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    p.aum_crore
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- 2. Average NAV per month for each of the 5 largest funds (using actual trading days only, is_filled = 0)
WITH top5_funds AS (
    SELECT amfi_code
    FROM fact_performance
    ORDER BY aum_crore DESC
    LIMIT 5
)
SELECT
    f.amfi_code,
    f.scheme_name,
    d.year_month,
    ROUND(AVG(n.nav), 4) AS avg_nav
FROM fact_nav n
JOIN top5_funds t ON n.amfi_code = t.amfi_code
JOIN dim_fund f ON n.amfi_code = f.amfi_code
JOIN dim_date d ON n.date_key = d.date_key
WHERE n.is_filled = 0
GROUP BY f.amfi_code, f.scheme_name, d.year_month
ORDER BY f.amfi_code, d.year_month;

-- 3. SIP inflow YoY growth by month (reported yoy_growth_pct vs LAG 12-month calculation)
SELECT
    d.year_month,
    s.sip_inflow_crore,
    s.yoy_growth_pct AS reported_yoy_growth_pct,
    ROUND(
        (s.sip_inflow_crore - LAG(s.sip_inflow_crore, 12) OVER (ORDER BY s.date_key))
        * 100.0
        / LAG(s.sip_inflow_crore, 12) OVER (ORDER BY s.date_key),
        2
    ) AS computed_yoy_growth_pct
FROM fact_sip_inflows s
JOIN dim_date d ON s.date_key = d.date_key
ORDER BY s.date_key;

-- 4. Transactions by state: count, total amount, and average amount
SELECT
    state,
    COUNT(*) AS transaction_count,
    ROUND(SUM(amount_inr), 2) AS total_amount_inr,
    ROUND(AVG(amount_inr), 2) AS avg_amount_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_inr DESC;

-- 5. Funds with expense_ratio_pct < 1, lowest first
SELECT
    amfi_code,
    scheme_name,
    fund_house,
    category,
    plan,
    expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct ASC;

-- 6. Net invested amount (SIP + Lumpsum - Redemption) per fund category
SELECT
    f.category,
    ROUND(SUM(CASE WHEN t.transaction_type IN ('SIP', 'Lumpsum') THEN t.amount_inr ELSE 0 END), 2) AS gross_inflow_inr,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Redemption' THEN t.amount_inr ELSE 0 END), 2) AS redemption_inr,
    ROUND(
        SUM(
            CASE
                WHEN t.transaction_type IN ('SIP', 'Lumpsum') THEN t.amount_inr
                WHEN t.transaction_type = 'Redemption' THEN -t.amount_inr
                ELSE 0
            END
        ),
        2
    ) AS net_invested_inr
FROM fact_transactions t
JOIN dim_fund f ON t.amfi_code = f.amfi_code
GROUP BY f.category
ORDER BY net_invested_inr DESC;

-- 7. Monthly transaction volume and amount trend by transaction_type
SELECT
    d.year_month,
    t.transaction_type,
    COUNT(*) AS transaction_count,
    ROUND(SUM(t.amount_inr), 2) AS total_amount_inr
FROM fact_transactions t
JOIN dim_date d ON t.date_key = d.date_key
GROUP BY d.year_month, t.transaction_type
ORDER BY d.year_month, t.transaction_type;

-- 8. Top 10 funds by 3-year outperformance over benchmark (alpha)
SELECT
    f.amfi_code,
    f.scheme_name,
    f.category,
    p.return_3yr_pct,
    p.benchmark_3yr_pct,
    ROUND(p.return_3yr_pct - p.benchmark_3yr_pct, 2) AS excess_return_3yr_pct,
    p.alpha
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.alpha DESC
LIMIT 10;

-- 9. T30 vs B30 city tier split of SIP transactions
SELECT
    city_tier,
    COUNT(*) AS sip_count,
    ROUND(SUM(amount_inr), 2) AS total_sip_inr,
    ROUND(SUM(amount_inr) * 100.0 / SUM(SUM(amount_inr)) OVER (), 2) AS share_pct
FROM fact_transactions
WHERE transaction_type = 'SIP'
GROUP BY city_tier
ORDER BY total_sip_inr DESC;

-- 10. AUM growth by fund house from first to last available date
WITH ranked_aum AS (
    SELECT
        a.fund_house,
        d.full_date,
        a.aum_crore,
        ROW_NUMBER() OVER (PARTITION BY a.fund_house ORDER BY a.date_key ASC) AS rn_first,
        ROW_NUMBER() OVER (PARTITION BY a.fund_house ORDER BY a.date_key DESC) AS rn_last
    FROM fact_aum a
    JOIN dim_date d ON a.date_key = d.date_key
)
SELECT
    first_row.fund_house,
    first_row.full_date AS first_date,
    first_row.aum_crore AS first_aum_crore,
    last_row.full_date AS last_date,
    last_row.aum_crore AS last_aum_crore,
    ROUND((last_row.aum_crore - first_row.aum_crore) * 100.0 / first_row.aum_crore, 2) AS aum_growth_pct
FROM ranked_aum first_row
JOIN ranked_aum last_row
    ON first_row.fund_house = last_row.fund_house
WHERE first_row.rn_first = 1
  AND last_row.rn_last = 1
ORDER BY aum_growth_pct DESC;
