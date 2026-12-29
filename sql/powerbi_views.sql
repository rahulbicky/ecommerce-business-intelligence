-- ============================================================================
-- E-Commerce Intelligence Platform — Power BI Import Views
-- Dialect: MySQL 8.0+
-- Prerequisites: sql/schema.sql and sql/warehouse.sql
--
-- Note: Core star-schema views (dim_customers, dim_products, dim_sellers,
-- dim_date, fact_orders, fact_order_items) are in sql/warehouse.sql.
-- This file adds pre-computed RFM and Cohort Retention views for Power BI
-- Import mode.
-- ============================================================================

USE ecommerce;

CREATE OR REPLACE VIEW vw_bi_rfm_customers AS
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
FROM rfm_scores;

CREATE OR REPLACE VIEW vw_bi_cohort_retention AS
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
GROUP BY a.cohort_month, s.cohort_size, a.months_since_first;
