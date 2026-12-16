-- Queries behind the e-commerce sales and profit dashboard.
-- analysis.py runs each block that starts with "-- name: <id>".
-- Dialect: SQLite. For PostgreSQL use to_char(order_date::date,'YYYY-MM') and
-- EXTRACT(); for MySQL use DATE_FORMAT(). Window functions work in all three.
-- Margin % = profit / sales. Every query reads the sales_enriched view.

-- name: kpis
SELECT
    ROUND(SUM(sales), 0)                                            AS sales,
    ROUND(SUM(profit), 0)                                           AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)                      AS margin_pct,
    COUNT(DISTINCT order_id)                                        AS orders,
    COUNT(DISTINCT customer_id)                                     AS customers,
    ROUND(SUM(sales) / COUNT(DISTINCT order_id), 0)                 AS avg_order_value,
    SUM(quantity)                                                   AS units,
    ROUND(AVG(discount_pct), 1)                                     AS avg_discount_pct,
    ROUND(100.0 * SUM(is_loss) / COUNT(*), 1)                       AS loss_lines_pct,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN is_returned = 1 THEN order_id END)
                / COUNT(DISTINCT order_id), 1)                      AS return_rate_pct
FROM sales_enriched;

-- name: yearly
SELECT
    year,
    COUNT(DISTINCT order_id)                       AS orders,
    ROUND(SUM(sales), 0)                           AS sales,
    ROUND(SUM(profit), 0)                          AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)     AS margin_pct
FROM sales_enriched
GROUP BY year
ORDER BY year;

-- name: monthly
SELECT
    month,
    COUNT(DISTINCT order_id)                       AS orders,
    ROUND(SUM(sales), 0)                           AS sales,
    ROUND(SUM(profit), 0)                          AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)     AS margin_pct
FROM sales_enriched
GROUP BY month
ORDER BY month;

-- name: monthly_yoy
-- Year-over-year growth: compare each month with the same month 12 rows earlier.
WITH m AS (
    SELECT month, SUM(sales) AS sales, SUM(profit) AS profit
    FROM sales_enriched
    GROUP BY month
)
SELECT
    month,
    ROUND(sales, 0)                                                     AS sales,
    ROUND(LAG(sales, 12) OVER (ORDER BY month), 0)                      AS sales_prev_year,
    ROUND(100.0 * (sales - LAG(sales, 12) OVER (ORDER BY month))
          / LAG(sales, 12) OVER (ORDER BY month), 1)                    AS sales_yoy_pct,
    ROUND(100.0 * (profit - LAG(profit, 12) OVER (ORDER BY month))
          / LAG(profit, 12) OVER (ORDER BY month), 1)                   AS profit_yoy_pct
FROM m
ORDER BY month;

-- name: category_profit
SELECT
    category,
    ROUND(SUM(sales), 0)                                              AS sales,
    ROUND(SUM(profit), 0)                                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)                        AS margin_pct,
    ROUND(100.0 * SUM(profit) / SUM(SUM(profit)) OVER (), 1)          AS share_of_profit_pct
FROM sales_enriched
GROUP BY category
ORDER BY profit DESC;

-- name: subcategory_profit
SELECT
    sub_category,
    category,
    ROUND(SUM(sales), 0)                              AS sales,
    ROUND(SUM(profit), 0)                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct,
    ROUND(AVG(discount_pct), 1)                       AS avg_discount_pct,
    ROUND(100.0 * SUM(is_loss) / COUNT(*), 1)         AS loss_lines_pct
FROM sales_enriched
GROUP BY sub_category, category
ORDER BY profit DESC;

-- name: discount_impact
-- How margin falls as discounts deepen.
SELECT
    discount_band,
    COUNT(*)                                          AS lines,
    ROUND(SUM(sales), 0)                              AS sales,
    ROUND(SUM(profit), 0)                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct,
    ROUND(100.0 * SUM(is_loss) / COUNT(*), 1)         AS loss_lines_pct
FROM sales_enriched
GROUP BY discount_band
ORDER BY MIN(discount_pct);

-- name: discount_by_subcategory
-- Margin of each sub-category at each discount band (a pivot-style view).
SELECT
    sub_category,
    discount_band,
    ROUND(SUM(profit), 0)                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct
FROM sales_enriched
GROUP BY sub_category, discount_band
ORDER BY sub_category, MIN(discount_pct);

-- name: region_profit
SELECT
    region,
    COUNT(DISTINCT order_id)                          AS orders,
    ROUND(SUM(sales), 0)                              AS sales,
    ROUND(SUM(profit), 0)                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct,
    ROUND(AVG(discount_pct), 1)                       AS avg_discount_pct
FROM sales_enriched
GROUP BY region
ORDER BY sales DESC;

-- name: segment_summary
SELECT
    segment,
    COUNT(DISTINCT customer_id)                                       AS customers,
    COUNT(DISTINCT order_id)                                          AS orders,
    ROUND(SUM(sales), 0)                                              AS sales,
    ROUND(SUM(profit), 0)                                             AS profit,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)                        AS margin_pct,
    ROUND(1.0 * COUNT(DISTINCT order_id) / COUNT(DISTINCT customer_id), 2) AS orders_per_customer
FROM sales_enriched
GROUP BY segment
ORDER BY sales DESC;

-- name: top_products
SELECT product_name, sub_category,
       ROUND(SUM(sales), 0)  AS sales,
       ROUND(SUM(profit), 0) AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1) AS margin_pct
FROM sales_enriched
GROUP BY product_name, sub_category
ORDER BY profit DESC
LIMIT 10;

-- name: weakest_products
SELECT product_name, sub_category,
       ROUND(SUM(sales), 0)  AS sales,
       ROUND(SUM(profit), 0) AS profit,
       ROUND(100.0 * SUM(profit) / SUM(sales), 1) AS margin_pct,
       ROUND(100.0 * SUM(is_loss) / COUNT(*), 1)  AS loss_lines_pct
FROM sales_enriched
GROUP BY product_name, sub_category
ORDER BY profit ASC
LIMIT 10;

-- name: ship_mode
SELECT
    ship_mode,
    COUNT(DISTINCT order_id)                          AS orders,
    ROUND(AVG(ship_days), 1)                          AS avg_ship_days,
    ROUND(SUM(sales), 0)                              AS sales,
    ROUND(100.0 * SUM(profit) / SUM(sales), 1)        AS margin_pct
FROM sales_enriched
GROUP BY ship_mode
ORDER BY orders DESC;

-- name: returns_by_category
SELECT
    category,
    COUNT(DISTINCT order_id)                                                     AS orders,
    COUNT(DISTINCT CASE WHEN is_returned = 1 THEN order_id END)                  AS returned_orders,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN is_returned = 1 THEN order_id END)
                / COUNT(DISTINCT order_id), 1)                                   AS return_rate_pct,
    ROUND(SUM(CASE WHEN is_returned = 1 THEN sales ELSE 0 END), 0)               AS returned_sales
FROM sales_enriched
GROUP BY category
ORDER BY return_rate_pct DESC;

-- name: customer_quartiles
-- Split customers into four equal groups by lifetime sales (NTILE) and see
-- how much of the revenue the top group brings in.
WITH cust AS (
    SELECT customer_id, SUM(sales) AS sales, SUM(profit) AS profit, COUNT(DISTINCT order_id) AS orders
    FROM sales_enriched
    GROUP BY customer_id
),
ranked AS (
    SELECT *, NTILE(4) OVER (ORDER BY sales DESC) AS quartile FROM cust
)
SELECT
    quartile,
    COUNT(*)                                          AS customers,
    ROUND(SUM(sales), 0)                              AS sales,
    ROUND(100.0 * SUM(sales) / SUM(SUM(sales)) OVER (), 1)   AS share_of_sales_pct,
    ROUND(AVG(orders), 1)                             AS avg_orders
FROM ranked
GROUP BY quartile
ORDER BY quartile;

-- name: repeat_customers
SELECT
    COUNT(*)                                                       AS customers,
    SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END)                    AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS repeat_pct
FROM (
    SELECT customer_id, COUNT(DISTINCT order_id) AS orders
    FROM sales_enriched
    GROUP BY customer_id
);

-- name: top_customers
SELECT
    RANK() OVER (ORDER BY SUM(sales) DESC)            AS rank,
    c.customer_name,
    c.segment,
    c.region,
    COUNT(DISTINCT s.order_id)                        AS orders,
    ROUND(SUM(s.sales), 0)                            AS sales,
    ROUND(SUM(s.profit), 0)                           AS profit
FROM sales_enriched s
JOIN customers c ON c.customer_id = s.customer_id
GROUP BY c.customer_id, c.customer_name, c.segment, c.region
ORDER BY rank
LIMIT 10;
