-- ============================================================================
-- E-Commerce Intelligence Platform — Machine Learning Results Schema
-- Dialect: MySQL 8.0+
-- ============================================================================

USE ecommerce;

CREATE TABLE IF NOT EXISTS ml_customer_segments (
    customer_unique_id VARCHAR(64)   NOT NULL,
    recency_days       INT           NOT NULL,
    frequency          INT           NOT NULL,
    monetary           DECIMAL(14,2) NOT NULL,
    cluster_id         INT           NOT NULL,
    segment_label      VARCHAR(64)   NOT NULL,
    sql_rfm_segment    VARCHAR(64)   NULL,
    pca_1              DECIMAL(10,4) NOT NULL,
    pca_2              DECIMAL(10,4) NOT NULL,
    model_version      VARCHAR(32)   NOT NULL,
    created_at         DATETIME      NOT NULL,
    PRIMARY KEY (customer_unique_id),
    INDEX idx_ml_seg_cluster (cluster_id),
    INDEX idx_ml_seg_label (segment_label)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_customer_segment_summary (
    cluster_id         INT           NOT NULL,
    segment_label      VARCHAR(64)   NOT NULL,
    customer_count     INT           NOT NULL,
    customer_share_pct DECIMAL(6,2)  NOT NULL,
    avg_recency_days   DECIMAL(10,2) NOT NULL,
    avg_frequency      DECIMAL(10,2) NOT NULL,
    avg_monetary       DECIMAL(12,2) NOT NULL,
    total_revenue      DECIMAL(14,2) NOT NULL,
    recommendation     TEXT          NOT NULL,
    model_version      VARCHAR(32)   NOT NULL,
    created_at         DATETIME      NOT NULL,
    PRIMARY KEY (cluster_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_revenue_forecasts (
    forecast_id       INT           AUTO_INCREMENT,
    granularity       VARCHAR(16)   NOT NULL,
    horizon_label     VARCHAR(16)   NOT NULL,
    forecast_date     DATE          NOT NULL,
    model_name        VARCHAR(64)   NOT NULL,
    predicted_revenue DECIMAL(14,2) NOT NULL,
    lower_ci          DECIMAL(14,2) NULL,
    upper_ci          DECIMAL(14,2) NULL,
    model_version     VARCHAR(32)   NOT NULL,
    created_at        DATETIME      NOT NULL,
    PRIMARY KEY (forecast_id),
    INDEX idx_ml_fc_gran_date (granularity, horizon_label, forecast_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_forecast_metrics (
    model_name    VARCHAR(64)   NOT NULL,
    granularity   VARCHAR(16)   NOT NULL,
    mae           DECIMAL(14,2) NOT NULL,
    rmse          DECIMAL(14,2) NOT NULL,
    mape          DECIMAL(10,4) NULL,
    wape          DECIMAL(10,4) NOT NULL,
    smape         DECIMAL(10,4) NOT NULL,
    is_best       TINYINT(1)    NOT NULL DEFAULT 0,
    train_start   DATE          NOT NULL,
    train_end     DATE          NOT NULL,
    test_start    DATE          NOT NULL,
    test_end      DATE          NOT NULL,
    model_version VARCHAR(32)   NOT NULL,
    created_at    DATETIME      NOT NULL,
    PRIMARY KEY (model_name, granularity)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_category_forecasts (
    product_category  VARCHAR(100)  NOT NULL,
    forecast_date     DATE          NOT NULL,
    model_name        VARCHAR(64)   NOT NULL,
    predicted_revenue DECIMAL(14,2) NOT NULL,
    lower_ci          DECIMAL(14,2) NULL,
    upper_ci          DECIMAL(14,2) NULL,
    model_version     VARCHAR(32)   NOT NULL,
    created_at        DATETIME      NOT NULL,
    PRIMARY KEY (product_category, forecast_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_frequent_itemsets (
    itemset_id    INT           AUTO_INCREMENT,
    level         VARCHAR(16)   NOT NULL,
    itemset_str   VARCHAR(512)  NOT NULL,
    item_count    INT           NOT NULL,
    support       DECIMAL(10,6) NOT NULL,
    model_version VARCHAR(32)   NOT NULL,
    created_at    DATETIME      NOT NULL,
    PRIMARY KEY (itemset_id),
    INDEX idx_ml_fi_level_sup (level, support)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_association_rules (
    rule_id       INT           AUTO_INCREMENT,
    level         VARCHAR(16)   NOT NULL,
    antecedents   VARCHAR(255)  NOT NULL,
    consequents   VARCHAR(255)  NOT NULL,
    support       DECIMAL(10,6) NOT NULL,
    confidence    DECIMAL(10,6) NOT NULL,
    lift          DECIMAL(10,4) NOT NULL,
    leverage      DECIMAL(10,6) NOT NULL,
    conviction    DECIMAL(12,4) NULL,
    model_version VARCHAR(32)   NOT NULL,
    created_at    DATETIME      NOT NULL,
    PRIMARY KEY (rule_id),
    INDEX idx_ml_ar_lookup (level, antecedents, lift)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ml_product_recommendations (
    rec_id           INT           AUTO_INCREMENT,
    level            VARCHAR(16)   NOT NULL,
    source_item      VARCHAR(255)  NOT NULL,
    recommended_item VARCHAR(255)  NOT NULL,
    rank_order       INT           NOT NULL,
    score_type       VARCHAR(32)   NOT NULL,
    support          DECIMAL(10,6) NULL,
    confidence       DECIMAL(10,6) NULL,
    lift             DECIMAL(10,4) NULL,
    model_version    VARCHAR(32)   NOT NULL,
    created_at       DATETIME      NOT NULL,
    PRIMARY KEY (rec_id),
    INDEX idx_ml_rec_lookup (level, source_item, rank_order)
) ENGINE=InnoDB;
