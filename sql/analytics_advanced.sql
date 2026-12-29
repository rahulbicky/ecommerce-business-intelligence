-- ============================================================================
-- E-Commerce Intelligence Platform — Extended Advanced SQL Analytics
-- Dialect: MySQL 8.0+
-- Prerequisites: sql/schema.sql and sql/warehouse.sql
-- ============================================================================

USE ecommerce;

-- ----------------------------------------------------------------------------
-- 1. Monthly Revenue, Orders, AOV, and Month-over-Month (MoM) Growth
-- ----------------------------------------------------------------------------
WITH monthly_kpis AS (
    SELECT DATE_FORMAT(order_purchase_timestamp, '%Y-%m') AS year_month_str,
           COUNT(order_id)                                AS total_orders,
           COUNT(DISTINCT customer_unique_id)             AS unique_customers,
           ROUND(SUM(total_payment_value), 2)             AS total_revenue,
           ROUND(AVG(total_payment_value), 2)             AS avg_order_value
    FROM fact_orders
    WHERE is_valid_order = 1
    GROUP BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')
)
SELECT year_month_str,
       total_orders,
       unique_customers,
       total_revenue,
       avg_order_value,
       ROUND(
           ((total_revenue - LAG(total_revenue, 1) OVER (ORDER BY year_month_str))
            / NULLIF(LAG(total_revenue, 1) OVER (ORDER BY year_month_str), 0)) * 100,
           2
       ) AS mom_revenue_growth_pct
FROM monthly_kpis
ORDER BY year_month_str;


-- ----------------------------------------------------------------------------
-- 2. RFM Customer Segmentation (Recency, Frequency, Monetary)
-- ----------------------------------------------------------------------------
WITH reference_date AS (
    SELECT MAX(order_purchase_timestamp) AS max_ts
    FROM fact_orders
    WHERE is_valid_order = 1
),
customer_rfm AS (
    SELECT fo.customer_unique_id,
           DATEDIFF(r.max_ts, MAX(fo.order_purchase_timestamp)) AS recency_days,
           COUNT(DISTINCT fo.order_id)                          AS frequency,
           ROUND(SUM(fo.total_payment_value), 2)                AS monetary
    FROM fact_orders fo
    CROSS JOIN reference_date r
    WHERE fo.is_valid_order = 1
    GROUP BY fo.customer_unique_id, r.max_ts
),
rfm_scores AS (
    SELECT customer_unique_id,
           recency_days,
           frequency,
           monetary,
           NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
           NTILE(5) OVER (ORDER BY frequency ASC)     AS f_score,
           NTILE(5) OVER (ORDER BY monetary ASC)      AS m_score
    FROM customer_rfm
)
SELECT customer_unique_id,
       recency_days,
       frequency,
       monetary,
       r_score,
       f_score,
       m_score,
       CASE
           WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
           WHEN r_score >= 3 AND f_score >= 3                  THEN 'Loyal Customers'
           WHEN r_score >= 4 AND f_score <= 2                  THEN 'Recent Customers'
           WHEN r_score <= 2 AND f_score >= 3                  THEN 'At Risk'
           ELSE 'Hibernating / Low Engagement'
       END AS rfm_segment
FROM rfm_scores
ORDER BY monetary DESC;


-- ----------------------------------------------------------------------------
-- 3. Monthly Cohort Retention Matrix
-- ----------------------------------------------------------------------------
WITH customer_cohorts AS (
    SELECT customer_unique_id,
           DATE_FORMAT(MIN(order_purchase_timestamp), '%Y-%m-01') AS cohort_month
    FROM fact_orders
    WHERE is_valid_order = 1
    GROUP BY customer_unique_id
),
customer_activity AS (
    SELECT fo.customer_unique_id,
           c.cohort_month,
           TIMESTAMPDIFF(
               MONTH,
               c.cohort_month,
               DATE_FORMAT(fo.order_purchase_timestamp, '%Y-%m-01')
           ) AS months_since_first
    FROM fact_orders fo
    JOIN customer_cohorts c ON fo.customer_unique_id = c.customer_unique_id
    WHERE fo.is_valid_order = 1
),
cohort_sizes AS (
    SELECT cohort_month,
           COUNT(DISTINCT customer_unique_id) AS cohort_size
    FROM customer_cohorts
    GROUP BY cohort_month
)
SELECT a.cohort_month,
       s.cohort_size,
       a.months_since_first,
       COUNT(DISTINCT a.customer_unique_id) AS active_customers,
       ROUND(
           (COUNT(DISTINCT a.customer_unique_id) / NULLIF(s.cohort_size, 0)) * 100,
           2
       ) AS retention_pct
FROM customer_activity a
JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
GROUP BY a.cohort_month, s.cohort_size, a.months_since_first
ORDER BY a.cohort_month, a.months_since_first;


-- ----------------------------------------------------------------------------
-- 4. Historical Customer Value & Repeat Purchase Behaviour
-- ----------------------------------------------------------------------------
WITH customer_summary AS (
    SELECT customer_unique_id,
           COUNT(DISTINCT order_id)                                     AS total_orders,
           ROUND(SUM(total_payment_value), 2)                           AS historical_clv,
           ROUND(AVG(total_payment_value), 2)                           AS avg_order_value,
           DATEDIFF(MAX(order_purchase_timestamp), MIN(order_purchase_timestamp)) AS lifespan_days
    FROM fact_orders
    WHERE is_valid_order = 1
    GROUP BY customer_unique_id
)
SELECT COUNT(*)                                                         AS total_unique_customers,
       SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END)                AS repeat_customers,
       ROUND(
           (SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)) * 100,
           2
       )                                                                AS repeat_purchase_rate_pct,
       ROUND(AVG(historical_clv), 2)                                    AS avg_historical_clv,
       ROUND(AVG(avg_order_value), 2)                                   AS overall_aov
FROM customer_summary;


-- ----------------------------------------------------------------------------
-- 5. Geographic Sales Analysis (Customer State)
-- ----------------------------------------------------------------------------
SELECT c.customer_state,
       COUNT(DISTINCT fo.order_id)           AS total_orders,
       COUNT(DISTINCT fo.customer_unique_id) AS unique_customers,
       ROUND(SUM(fo.total_payment_value), 2) AS total_revenue,
       ROUND(AVG(fo.total_payment_value), 2) AS avg_order_value
FROM fact_orders fo
JOIN dim_customers c ON fo.customer_id = c.customer_id
WHERE fo.is_valid_order = 1
GROUP BY c.customer_state
ORDER BY total_revenue DESC;


-- ----------------------------------------------------------------------------
-- 6. Payment Behaviour Analysis
-- ----------------------------------------------------------------------------
SELECT p.payment_type,
       COUNT(DISTINCT p.order_id)        AS orders_count,
       ROUND(SUM(p.payment_value), 2)    AS total_payment_value,
       ROUND(AVG(p.payment_installments), 2) AS avg_installments,
       ROUND(AVG(p.payment_value), 2)    AS avg_payment_amount
FROM payments p
JOIN fact_orders fo ON p.order_id = fo.order_id
WHERE fo.is_valid_order = 1
GROUP BY p.payment_type
ORDER BY total_payment_value DESC;


-- ----------------------------------------------------------------------------
-- 7. Delivery SLA Analysis by Customer State
-- ----------------------------------------------------------------------------
SELECT c.customer_state,
       COUNT(fo.order_id)                     AS delivered_orders,
       ROUND(AVG(fo.delivery_days), 2)        AS avg_delivery_days,
       SUM(fo.is_late_delivery)               AS late_orders,
       ROUND(
           (SUM(fo.is_late_delivery) / NULLIF(COUNT(fo.order_id), 0)) * 100,
           2
       )                                      AS late_delivery_pct
FROM fact_orders fo
JOIN dim_customers c ON fo.customer_id = c.customer_id
WHERE fo.is_valid_order = 1
  AND fo.delivery_days IS NOT NULL
GROUP BY c.customer_state
ORDER BY late_delivery_pct DESC;


-- ----------------------------------------------------------------------------
-- 8. Revenue Reconciliation Check (Order Grain vs. Item Allocation Grain)
-- ----------------------------------------------------------------------------
SELECT ROUND((SELECT COALESCE(SUM(total_payment_value), 0) FROM fact_orders WHERE is_valid_order = 1 AND item_count > 0), 2)
           AS valid_orders_with_items_revenue,
       ROUND((SELECT COALESCE(SUM(allocated_payment_value), 0) FROM fact_order_items WHERE is_valid_order = 1), 2)
           AS allocated_items_revenue;
