-- ============================================================================
-- E-Commerce Intelligence Platform — Read-Only MySQL Account for AI & BI App
-- Run as MySQL admin (root) to provision least-privilege read-only access.
-- Replace <CHANGE_ME_STRONG_PASSWORD> with the value set in your .env file.
-- ============================================================================

CREATE USER IF NOT EXISTS 'ecommerce_readonly'@'localhost'
    IDENTIFIED BY '<CHANGE_ME_STRONG_PASSWORD>';

REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'ecommerce_readonly'@'localhost';

-- Grant SELECT ONLY on approved dimensional views, payments, and ML tables
GRANT SELECT ON ecommerce.dim_customers                TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.dim_date                     TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.dim_products                 TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.dim_sellers                  TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.fact_orders                  TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.fact_order_items             TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.payments                     TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.vw_bi_rfm_customers          TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.vw_bi_cohort_retention       TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_customer_segment_summary  TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_revenue_forecasts         TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_forecast_metrics          TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_category_forecasts        TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_frequent_itemsets         TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_association_rules         TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.ml_product_recommendations   TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_refresh_metadata          TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_dim_customers             TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_dim_date                  TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_dim_products              TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_dim_sellers               TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_fact_orders               TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_fact_order_items          TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_rfm_customers             TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_cohort_retention          TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_agg_executive_summary     TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_agg_category_summary      TO 'ecommerce_readonly'@'localhost';
GRANT SELECT ON ecommerce.wh_agg_seller_summary        TO 'ecommerce_readonly'@'localhost';

FLUSH PRIVILEGES;
