-- =====================================================================
-- Analysis queries (each block starts with "-- name: <query_name>")
-- src/analysis.py reads this file and runs every block by its name.
-- Revenue always comes from the sales_fact view (Delivered orders only).
-- =====================================================================

-- name: kpi_summary
-- Headline numbers for the whole period.
SELECT
    COUNT(DISTINCT order_id)                                   AS total_orders,
    COUNT(DISTINCT customer_id)                                AS active_customers,
    SUM(quantity)                                              AS units_sold,
    ROUND(SUM(line_revenue), 2)                                AS net_revenue,
    ROUND(SUM(line_profit), 2)                                 AS gross_profit,
    ROUND(100.0 * SUM(line_profit) / SUM(line_revenue), 2)     AS profit_margin_pct,
    ROUND(SUM(line_revenue) / COUNT(DISTINCT order_id), 2)     AS avg_order_value
FROM sales_fact;

-- name: yearly_revenue
-- Year over year comparison.
SELECT
    order_year,
    COUNT(DISTINCT order_id)        AS orders,
    ROUND(SUM(line_revenue), 2)     AS revenue,
    ROUND(SUM(line_profit), 2)      AS profit
FROM sales_fact
GROUP BY order_year
ORDER BY order_year;

-- name: monthly_revenue
-- Monthly trend with month-over-month growth (LAG window function).
WITH monthly AS (
    SELECT
        order_month,
        COUNT(DISTINCT order_id)     AS orders,
        ROUND(SUM(line_revenue), 2)  AS revenue,
        ROUND(SUM(line_profit), 2)   AS profit
    FROM sales_fact
    GROUP BY order_month
)
SELECT
    order_month,
    orders,
    revenue,
    profit,
    ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
                / LAG(revenue) OVER (ORDER BY order_month), 1) AS mom_growth_pct
FROM monthly
ORDER BY order_month;

-- name: category_performance
-- Revenue, profit, margin and share of total revenue per category.
SELECT
    category,
    SUM(quantity)                                                       AS units_sold,
    ROUND(SUM(line_revenue), 2)                                         AS revenue,
    ROUND(SUM(line_profit), 2)                                          AS profit,
    ROUND(100.0 * SUM(line_profit) / SUM(line_revenue), 1)              AS margin_pct,
    ROUND(100.0 * SUM(line_revenue) / SUM(SUM(line_revenue)) OVER (), 1) AS revenue_share_pct
FROM sales_fact
GROUP BY category
ORDER BY revenue DESC;

-- name: top_products
-- Top 10 products by revenue (RANK window function inside a CTE).
WITH product_totals AS (
    SELECT
        product_name,
        category,
        SUM(quantity)                AS units_sold,
        ROUND(SUM(line_revenue), 2)  AS revenue,
        ROUND(SUM(line_profit), 2)   AS profit
    FROM sales_fact
    GROUP BY product_name, category
),
ranked AS (
    SELECT *, RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
    FROM product_totals
)
SELECT revenue_rank, product_name, category, units_sold, revenue, profit
FROM ranked
WHERE revenue_rank <= 10
ORDER BY revenue_rank;

-- name: city_performance
-- Which cities bring the most revenue.
SELECT
    city,
    COUNT(DISTINCT customer_id)                                          AS customers,
    COUNT(DISTINCT order_id)                                             AS orders,
    ROUND(SUM(line_revenue), 2)                                          AS revenue,
    ROUND(100.0 * SUM(line_revenue) / SUM(SUM(line_revenue)) OVER (), 1) AS revenue_share_pct
FROM sales_fact
GROUP BY city
ORDER BY revenue DESC;

-- name: payment_methods
-- Payment preference across ALL orders.
SELECT
    payment_method,
    COUNT(*)                                          AS orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM orders
GROUP BY payment_method
ORDER BY orders DESC;

-- name: order_status
-- Delivered vs returned vs cancelled (uses every order, not only delivered).
SELECT
    order_status,
    COUNT(*)                                          AS orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM orders
GROUP BY order_status
ORDER BY orders DESC;

-- name: top_customers
-- The 10 customers who spent the most.
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(DISTINCT s.order_id)      AS orders,
    ROUND(SUM(s.line_revenue), 2)   AS total_spent
FROM sales_fact s
JOIN customers c ON c.customer_id = s.customer_id
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_spent DESC
LIMIT 10;

-- name: repeat_customers
-- One-time buyers versus repeat buyers and how much revenue each group brings.
WITH per_customer AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id)  AS orders,
        SUM(line_revenue)         AS revenue
    FROM sales_fact
    GROUP BY customer_id
)
SELECT
    CASE WHEN orders = 1 THEN 'One-time buyer' ELSE 'Repeat buyer' END AS customer_type,
    COUNT(*)                                                           AS customers,
    ROUND(SUM(revenue), 2)                                             AS revenue,
    ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1)         AS revenue_share_pct
FROM per_customer
GROUP BY CASE WHEN orders = 1 THEN 'One-time buyer' ELSE 'Repeat buyer' END
ORDER BY customers DESC;

-- name: discount_impact
-- Do bigger discounts sell more units, and what do they cost in margin?
SELECT
    discount_pct,
    COUNT(*)                                                    AS order_lines,
    ROUND(AVG(quantity), 2)                                     AS avg_quantity_per_line,
    ROUND(SUM(line_revenue), 2)                                 AS revenue,
    ROUND(100.0 * SUM(line_profit) / SUM(line_revenue), 1)      AS margin_pct
FROM sales_fact
GROUP BY discount_pct
ORDER BY discount_pct;
