-- ============================================================================
-- E-Commerce Intelligence Platform — Materialized Warehouse Tables & Indexes
-- Dialect: MySQL 8.0+
-- Purpose: Eliminate 11s-28s view-scan bottlenecks by materializing core fact,
--          dimension, RFM, and cohort retention tables with targeted indexes.
-- Note: Existing views (fact_orders, fact_order_items, dim_*, vw_bi_*) are
--       preserved untouched for 100% Power BI & backward compatibility.
-- ============================================================================

USE ecommerce;

-- ----------------------------------------------------------------------------
-- 1. Metadata: Warehouse Refresh & Freshness Tracking
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wh_refresh_metadata (
    table_name       VARCHAR(64) NOT NULL,
    row_count        INT         NOT NULL,
    checksum_revenue DECIMAL(16,2) NULL,
    duration_ms      INT         NOT NULL,
    status           VARCHAR(32) NOT NULL,
    refreshed_at     DATETIME    NOT NULL,
    PRIMARY KEY (table_name)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Materialized Dimension Tables
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wh_dim_customers (
    customer_id              VARCHAR(64)  NOT NULL,
    customer_unique_id       VARCHAR(64)  NOT NULL,
    customer_zip_code_prefix VARCHAR(16)  NULL,
    customer_city            VARCHAR(100) NOT NULL,
    customer_state           CHAR(2)      NOT NULL,
    PRIMARY KEY (customer_id),
    INDEX idx_wh_cust_unique (customer_unique_id),
    INDEX idx_wh_cust_state (customer_state)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_dim_products (
    product_id                 VARCHAR(64)   NOT NULL,
    product_category           VARCHAR(100)  NOT NULL,
    product_name_length        INT           NULL,
    product_description_length INT           NULL,
    product_photos_qty         INT           NULL,
    product_weight_g           DECIMAL(10,2) NULL,
    product_length_cm          DECIMAL(10,2) NULL,
    product_height_cm          DECIMAL(10,2) NULL,
    product_width_cm           DECIMAL(10,2) NULL,
    PRIMARY KEY (product_id),
    INDEX idx_wh_prod_cat (product_category)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_dim_sellers (
    seller_id              VARCHAR(64)  NOT NULL,
    seller_zip_code_prefix VARCHAR(16)  NULL,
    seller_city            VARCHAR(100) NOT NULL,
    seller_state           CHAR(2)      NOT NULL,
    PRIMARY KEY (seller_id),
    INDEX idx_wh_seller_state (seller_state)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_dim_date (
    date_key       DATE        NOT NULL,
    year_num       INT         NOT NULL,
    quarter_num    INT         NOT NULL,
    month_num      INT         NOT NULL,
    month_name     VARCHAR(16) NOT NULL,
    year_month_str CHAR(7)     NOT NULL,
    day_of_month   INT         NOT NULL,
    day_of_week    INT         NOT NULL,
    day_name       VARCHAR(16) NOT NULL,
    is_weekend     TINYINT(1)  NOT NULL,
    PRIMARY KEY (date_key),
    INDEX idx_wh_date_ym (year_month_str),
    INDEX idx_wh_date_yr (year_num)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Materialized Fact Tables (Indexed for Analytical Queries)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wh_fact_orders (
    order_id                 VARCHAR(64)   NOT NULL,
    customer_id              VARCHAR(64)   NOT NULL,
    customer_unique_id       VARCHAR(64)   NOT NULL,
    order_date_key           DATE          NOT NULL,
    order_status             VARCHAR(32)   NOT NULL,
    is_valid_order           TINYINT(1)    NOT NULL,
    order_purchase_timestamp DATETIME      NOT NULL,
    order_approved_at        DATETIME      NULL,
    delivered_customer_date  DATETIME      NULL,
    estimated_delivery_date  DATETIME      NULL,
    delivery_days            INT           NULL,
    is_late_delivery         TINYINT(1)    NOT NULL,
    item_count               INT           NOT NULL,
    items_subtotal           DECIMAL(14,2) NOT NULL,
    freight_total            DECIMAL(14,2) NOT NULL,
    gross_order_value        DECIMAL(14,2) NOT NULL,
    total_payment_value      DECIMAL(14,2) NOT NULL,
    max_installments         INT           NOT NULL,
    payment_count            INT           NOT NULL,
    primary_payment_type     VARCHAR(32)   NULL,
    PRIMARY KEY (order_id),
    INDEX idx_wh_fo_valid_date (is_valid_order, order_date_key),
    INDEX idx_wh_fo_valid_cust (is_valid_order, customer_unique_id),
    INDEX idx_wh_fo_cust_id (customer_id),
    INDEX idx_wh_fo_valid_deliv (is_valid_order, delivery_days, is_late_delivery)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_fact_order_items (
    order_id                VARCHAR(64)   NOT NULL,
    order_item_id           INT           NOT NULL,
    product_id              VARCHAR(64)   NOT NULL,
    seller_id               VARCHAR(64)   NOT NULL,
    customer_id             VARCHAR(64)   NOT NULL,
    customer_unique_id      VARCHAR(64)   NOT NULL,
    order_date_key          DATE          NOT NULL,
    order_status            VARCHAR(32)   NOT NULL,
    is_valid_order          TINYINT(1)    NOT NULL,
    shipping_limit_date     DATETIME      NULL,
    price                   DECIMAL(12,2) NOT NULL,
    freight_value           DECIMAL(12,2) NOT NULL,
    item_gross_value        DECIMAL(14,2) NOT NULL,
    allocated_payment_value DECIMAL(14,4) NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    INDEX idx_wh_foi_valid_prod (is_valid_order, product_id),
    INDEX idx_wh_foi_valid_seller (is_valid_order, seller_id),
    INDEX idx_wh_foi_valid_date (is_valid_order, order_date_key)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Precomputed Analytical Aggregations (RFM & Cohort Retention)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wh_rfm_customers (
    customer_unique_id VARCHAR(64)   NOT NULL,
    recency_days       INT           NOT NULL,
    frequency          INT           NOT NULL,
    monetary           DECIMAL(14,2) NOT NULL,
    r_score            INT           NOT NULL,
    f_score            INT           NOT NULL,
    m_score            INT           NOT NULL,
    rfm_segment        VARCHAR(64)   NOT NULL,
    PRIMARY KEY (customer_unique_id),
    INDEX idx_wh_rfm_seg (rfm_segment)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_cohort_retention (
    cohort_month       VARCHAR(10)   NOT NULL,
    cohort_size        INT           NOT NULL,
    months_since_first INT           NOT NULL,
    active_customers   INT           NOT NULL,
    retention_pct      DECIMAL(6,2)  NOT NULL,
    PRIMARY KEY (cohort_month, months_since_first)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Precomputed Rollup Tables for Sub-Second Uncached API Responses
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS wh_agg_executive_summary (
    summary_id            TINYINT       NOT NULL,
    total_orders          INT           NOT NULL,
    unique_customers      INT           NOT NULL,
    total_revenue         DECIMAL(16,2) NOT NULL,
    aov                   DECIMAL(12,2) NOT NULL,
    repeat_customers      INT           NOT NULL,
    repeat_purchase_rate  DECIMAL(6,2)  NOT NULL,
    on_time_delivery_pct  DECIMAL(6,2)  NOT NULL,
    avg_delivery_days     DECIMAL(8,2)  NOT NULL,
    PRIMARY KEY (summary_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_agg_category_summary (
    product_category VARCHAR(100)  NOT NULL,
    revenue          DECIMAL(16,2) NOT NULL,
    orders           INT           NOT NULL,
    items_sold       INT           NOT NULL,
    PRIMARY KEY (product_category),
    INDEX idx_wh_agg_cat_rev (revenue DESC)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS wh_agg_seller_summary (
    seller_id    VARCHAR(64)   NOT NULL,
    seller_state CHAR(2)       NOT NULL,
    orders       INT           NOT NULL,
    items_sold   INT           NOT NULL,
    revenue      DECIMAL(16,2) NOT NULL,
    freight      DECIMAL(16,2) NOT NULL,
    PRIMARY KEY (seller_id),
    INDEX idx_wh_agg_sel_rev (revenue DESC),
    INDEX idx_wh_agg_sel_state_rev (seller_state, revenue DESC)
) ENGINE=InnoDB;
