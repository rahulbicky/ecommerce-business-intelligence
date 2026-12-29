-- ============================================================================
-- E-Commerce Intelligence Platform — Analytical Dimensional Model (Views)
-- Dialect: MySQL 8.0+
--
-- Grain Guarantees:
--   dim_customers    : 1 row per customer_id (carries customer_unique_id)
--   dim_products     : 1 row per product_id
--   dim_sellers      : 1 row per seller_id
--   dim_date         : 1 row per calendar date present in orders
--   fact_orders      : 1 row per order_id (payments & items pre-aggregated)
--   fact_order_items : 1 row per (order_id, order_item_id) with proportional
--                      allocated_payment_value so item sums reconcile to orders
-- ============================================================================

USE ecommerce;

-- ----------------------------------------------------------------------------
-- Dimension: Customers
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dim_customers AS
SELECT
    customer_id,
    COALESCE(NULLIF(TRIM(customer_unique_id), ''), customer_id) AS customer_unique_id,
    customer_zip_code_prefix,
    UPPER(TRIM(customer_city))  AS customer_city,
    UPPER(TRIM(customer_state)) AS customer_state
FROM customers;

-- ----------------------------------------------------------------------------
-- Dimension: Products (uses English category translation when available)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dim_products AS
SELECT
    p.product_id,
    COALESCE(
        NULLIF(UPPER(TRIM(ct.product_category_name_english)), ''),
        NULLIF(UPPER(TRIM(p.product_category)), ''),
        'UNKNOWN'
    ) AS product_category,
    p.product_name_length,
    p.product_description_length,
    p.product_photos_qty,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm
FROM products p
LEFT JOIN category_translation ct
    ON p.product_category = ct.product_category;

-- ----------------------------------------------------------------------------
-- Dimension: Sellers
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dim_sellers AS
SELECT
    seller_id,
    seller_zip_code_prefix,
    UPPER(TRIM(seller_city))  AS seller_city,
    UPPER(TRIM(seller_state)) AS seller_state
FROM sellers;

-- ----------------------------------------------------------------------------
-- Dimension: Date (Contiguous calendar spine from min to max order date)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW dim_date AS
WITH digits AS (
    SELECT 0 AS d UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4
    UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9
),
seq AS (
    SELECT a.d + (10 * b.d) + (100 * c.d) + (1000 * d.d) AS n
    FROM digits a CROSS JOIN digits b CROSS JOIN digits c CROSS JOIN digits d
),
bounds AS (
    SELECT DATE(MIN(order_purchase_timestamp)) AS min_d,
           DATE(MAX(order_purchase_timestamp)) AS max_d
    FROM orders
),
calendar AS (
    SELECT DATE_ADD(b.min_d, INTERVAL s.n DAY) AS date_key
    FROM bounds b
    JOIN seq s ON DATE_ADD(b.min_d, INTERVAL s.n DAY) <= b.max_d
)
SELECT
    date_key,
    YEAR(date_key)                         AS year_num,
    QUARTER(date_key)                      AS quarter_num,
    MONTH(date_key)                        AS month_num,
    MONTHNAME(date_key)                    AS month_name,
    DATE_FORMAT(date_key, '%Y-%m')         AS year_month_str,
    DAY(date_key)                          AS day_of_month,
    DAYOFWEEK(date_key)                    AS day_of_week,
    DAYNAME(date_key)                      AS day_name,
    CASE WHEN DAYOFWEEK(date_key) IN (1, 7) THEN 1 ELSE 0 END AS is_weekend
FROM calendar;

-- ----------------------------------------------------------------------------
-- Fact: Orders (Grain: 1 row per order_id)
-- Business Definition:
--   - Completed/valid order: order_status NOT IN ('canceled', 'unavailable')
--   - Order revenue: SUM(payment_value) at order_id grain
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW fact_orders AS
WITH order_payments AS (
    SELECT
        order_id,
        ROUND(SUM(payment_value), 2)          AS total_payment_value,
        MAX(payment_installments)             AS max_installments,
        COUNT(*)                              AS payment_count,
        MIN(payment_type)                     AS primary_payment_type
    FROM payments
    GROUP BY order_id
),
order_item_totals AS (
    SELECT
        order_id,
        COUNT(*)                              AS item_count,
        ROUND(SUM(price), 2)                  AS items_subtotal,
        ROUND(SUM(freight_value), 2)          AS freight_total,
        ROUND(SUM(price + freight_value), 2)  AS gross_order_value
    FROM order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.customer_id,
    COALESCE(NULLIF(TRIM(c.customer_unique_id), ''), c.customer_id) AS customer_unique_id,
    DATE(o.order_purchase_timestamp)                                AS order_date_key,
    o.order_status,
    CASE
        WHEN LOWER(o.order_status) NOT IN ('canceled', 'unavailable') THEN 1
        ELSE 0
    END                                                             AS is_valid_order,
    o.order_purchase_timestamp,
    o.order_approved_at,
    COALESCE(o.order_delivered_customer_date, d.delivered_customer_date) AS delivered_customer_date,
    COALESCE(o.order_estimated_delivery_date, d.estimated_delivery_date) AS estimated_delivery_date,
    DATEDIFF(
        COALESCE(o.order_delivered_customer_date, d.delivered_customer_date),
        o.order_purchase_timestamp
    )                                                               AS delivery_days,
    CASE
        WHEN COALESCE(o.order_delivered_customer_date, d.delivered_customer_date) IS NOT NULL
         AND COALESCE(o.order_estimated_delivery_date, d.estimated_delivery_date) IS NOT NULL
         AND COALESCE(o.order_delivered_customer_date, d.delivered_customer_date)
             > COALESCE(o.order_estimated_delivery_date, d.estimated_delivery_date)
        THEN 1 ELSE 0
    END                                                             AS is_late_delivery,
    COALESCE(oit.item_count, 0)                                     AS item_count,
    COALESCE(oit.items_subtotal, 0.00)                              AS items_subtotal,
    COALESCE(oit.freight_total, 0.00)                               AS freight_total,
    COALESCE(oit.gross_order_value, 0.00)                           AS gross_order_value,
    COALESCE(op.total_payment_value, 0.00)                          AS total_payment_value,
    COALESCE(op.max_installments, 0)                                AS max_installments,
    COALESCE(op.payment_count, 0)                                   AS payment_count,
    op.primary_payment_type
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN delivery d ON o.order_id = d.order_id
LEFT JOIN order_payments op ON o.order_id = op.order_id
LEFT JOIN order_item_totals oit ON o.order_id = oit.order_id;

-- ----------------------------------------------------------------------------
-- Fact: Order Items (Grain: 1 row per (order_id, order_item_id))
-- Allocation Rule:
--   Allocates order-level total_payment_value proportionally by each item's
--   share of (price + freight_value) within the order, with equal-split
--   fallback if gross_order_value = 0.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW fact_order_items AS
WITH order_payments AS (
    SELECT
        order_id,
        ROUND(SUM(payment_value), 2) AS total_payment_value
    FROM payments
    GROUP BY order_id
),
order_totals AS (
    SELECT
        order_id,
        COUNT(*)                             AS item_count,
        SUM(price + freight_value)           AS gross_order_value
    FROM order_items
    GROUP BY order_id
)
SELECT
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    oi.seller_id,
    o.customer_id,
    COALESCE(NULLIF(TRIM(c.customer_unique_id), ''), c.customer_id) AS customer_unique_id,
    DATE(o.order_purchase_timestamp)                                AS order_date_key,
    o.order_status,
    CASE
        WHEN LOWER(o.order_status) NOT IN ('canceled', 'unavailable') THEN 1
        ELSE 0
    END                                                             AS is_valid_order,
    oi.shipping_limit_date,
    oi.price,
    oi.freight_value,
    (oi.price + oi.freight_value)                                   AS item_gross_value,
    ROUND(
        CASE
            WHEN ot.gross_order_value > 0 THEN
                COALESCE(op.total_payment_value, 0.00)
                * ((oi.price + oi.freight_value) / ot.gross_order_value)
            WHEN ot.item_count > 0 THEN
                COALESCE(op.total_payment_value, 0.00) / ot.item_count
            ELSE 0.00
        END,
        4
    )                                                               AS allocated_payment_value
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_totals ot ON oi.order_id = ot.order_id
LEFT JOIN order_payments op ON oi.order_id = op.order_id;
