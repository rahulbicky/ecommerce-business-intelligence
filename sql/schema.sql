-- ============================================================================
-- E-Commerce Intelligence Platform — Operational MySQL Schema
-- Dialect: MySQL 8.0+
-- Purpose: Explicit normalized schema with primary keys, composite keys,
--          foreign keys, DECIMAL monetary types, DATETIME timestamps, and
--          query-performance indexes.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS ecommerce
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ecommerce;

-- ----------------------------------------------------------------------------
-- 1. Customers (Grain: 1 row per order-level customer_id;
--               customer_unique_id identifies the persistent person)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    customer_id              VARCHAR(64)  NOT NULL,
    customer_unique_id       VARCHAR(64)  NULL,
    customer_zip_code_prefix VARCHAR(16)  NULL,
    customer_city            VARCHAR(100) NOT NULL,
    customer_state           CHAR(2)      NOT NULL,
    PRIMARY KEY (customer_id),
    INDEX idx_customers_unique_id (customer_unique_id),
    INDEX idx_customers_state_city (customer_state, customer_city)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Orders (Grain: 1 row per order_id)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS orders (
    order_id                      VARCHAR(64) NOT NULL,
    customer_id                   VARCHAR(64) NOT NULL,
    order_status                  VARCHAR(32) NOT NULL,
    order_purchase_timestamp      DATETIME    NOT NULL,
    order_approved_at             DATETIME    NULL,
    order_delivered_carrier_date  DATETIME    NULL,
    order_delivered_customer_date DATETIME    NULL,
    order_estimated_delivery_date DATETIME    NULL,
    PRIMARY KEY (order_id),
    INDEX idx_orders_customer_id (customer_id),
    INDEX idx_orders_purchase_ts (order_purchase_timestamp),
    INDEX idx_orders_status (order_status),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Products (Grain: 1 row per product_id)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    product_id                 VARCHAR(64)   NOT NULL,
    product_category           VARCHAR(100)  NULL,
    product_name_length        INT           NULL,
    product_description_length INT           NULL,
    product_photos_qty         INT           NULL,
    product_weight_g           DECIMAL(10,2) NULL,
    product_length_cm          DECIMAL(10,2) NULL,
    product_height_cm          DECIMAL(10,2) NULL,
    product_width_cm           DECIMAL(10,2) NULL,
    PRIMARY KEY (product_id),
    INDEX idx_products_category (product_category)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3b. Product Category Translation (Optional English mapping)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS category_translation (
    product_category              VARCHAR(100) NOT NULL,
    product_category_name_english VARCHAR(100) NOT NULL,
    PRIMARY KEY (product_category)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Sellers (Grain: 1 row per seller_id)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sellers (
    seller_id              VARCHAR(64)  NOT NULL,
    seller_zip_code_prefix VARCHAR(16)  NULL,
    seller_city            VARCHAR(100) NOT NULL,
    seller_state           CHAR(2)      NOT NULL,
    PRIMARY KEY (seller_id),
    INDEX idx_sellers_state (seller_state)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Order Items (Grain: 1 row per (order_id, order_item_id))
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS order_items (
    order_id            VARCHAR(64)   NOT NULL,
    order_item_id       INT           NOT NULL,
    product_id          VARCHAR(64)   NOT NULL,
    seller_id           VARCHAR(64)   NOT NULL,
    shipping_limit_date DATETIME      NULL,
    price               DECIMAL(12,2) NOT NULL,
    freight_value       DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (order_id, order_item_id),
    INDEX idx_order_items_product_id (product_id),
    INDEX idx_order_items_seller_id (seller_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_seller
        FOREIGN KEY (seller_id) REFERENCES sellers (seller_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. Payments (Grain: 1 row per (order_id, payment_sequential))
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS payments (
    order_id             VARCHAR(64)   NOT NULL,
    payment_sequential   INT           NOT NULL DEFAULT 1,
    payment_type         VARCHAR(32)   NOT NULL,
    payment_installments INT           NOT NULL DEFAULT 1,
    payment_value        DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential),
    INDEX idx_payments_type (payment_type),
    CONSTRAINT fk_payments_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. Delivery (Grain: 1 row per order_id)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS delivery (
    order_id                VARCHAR(64) NOT NULL,
    delivery_status         VARCHAR(32) NULL,
    delivered_carrier_date  DATETIME    NULL,
    delivered_customer_date DATETIME    NULL,
    estimated_delivery_date DATETIME    NULL,
    PRIMARY KEY (order_id),
    CONSTRAINT fk_delivery_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 8. ETL Execution Audit Log (Grain: 1 row per (run_id, table_name))
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS etl_load_log (
    run_id        VARCHAR(64) NOT NULL,
    table_name    VARCHAR(64) NOT NULL,
    started_at    DATETIME    NOT NULL,
    finished_at   DATETIME    NULL,
    status        VARCHAR(20) NOT NULL,
    rows_read     INT         NOT NULL DEFAULT 0,
    rows_loaded   INT         NOT NULL DEFAULT 0,
    rows_rejected INT         NOT NULL DEFAULT 0,
    message       TEXT        NULL,
    PRIMARY KEY (run_id, table_name)
) ENGINE=InnoDB;
