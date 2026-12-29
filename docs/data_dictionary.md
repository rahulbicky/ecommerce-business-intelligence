# Data Dictionary & Business Metric Definitions

## 1. Operational Tables (`sql/schema.sql`)

| Table | Grain | Primary Key | Foreign Keys |
|---|---|---|---|
| `customers` | 1 row per order-level `customer_id` | `customer_id` | — |
| `orders` | 1 row per `order_id` | `order_id` | `customer_id` $\rightarrow$ `customers` |
| `products` | 1 row per `product_id` | `product_id` | — |
| `sellers` | 1 row per `seller_id` | `seller_id` | — |
| `order_items` | 1 row per `(order_id, order_item_id)` | `(order_id, order_item_id)` | `order_id`, `product_id`, `seller_id` |
| `payments` | 1 row per `(order_id, payment_sequential)` | `(order_id, payment_sequential)` | `order_id` $\rightarrow$ `orders` |
| `delivery` | 1 row per `order_id` | `order_id` | `order_id` $\rightarrow$ `orders` |
| `etl_load_log` | 1 row per `(run_id, table_name)` | `(run_id, table_name)` | — |

### Key Columns & Data Types
- **Monetary fields** (`price`, `freight_value`, `payment_value`): `DECIMAL(12,2)` (non-negative).
- **Timestamps** (`order_purchase_timestamp`, `order_approved_at`, `shipping_limit_date`, delivery dates): `DATETIME`.
- **Identifiers** (`customer_id`, `customer_unique_id`, `order_id`, `product_id`, `seller_id`): `VARCHAR(64)`.
- **State codes** (`customer_state`, `seller_state`): `CHAR(2)` uppercase.

---

## 2. Analytical Dimensional Views (`sql/warehouse.sql`)

| View | Grain | Key Purpose |
|---|---|---|
| `dim_customers` | 1 row per `customer_id` | Standardizes `customer_city`/`customer_state` and falls back `customer_unique_id` to `customer_id` if null. |
| `dim_products` | 1 row per `product_id` | Uppercases `product_category` and maps missing categories to `'UNKNOWN'`. |
| `dim_sellers` | 1 row per `seller_id` | Standardizes `seller_city`/`seller_state`. |
| `dim_date` | 1 row per distinct purchase date | Calendar attributes (`year_num`, `quarter_num`, `month_num`, `month_name`, `year_month_str`, `is_weekend`). |
| `fact_orders` | 1 row per `order_id` | Pre-aggregates `payments` and `order_items` at order grain; computes `is_valid_order`, `delivery_days`, `is_late_delivery`. |
| `fact_order_items` | 1 row per `(order_id, order_item_id)` | Allocates order-level `total_payment_value` proportionally by `(price + freight_value) / gross_order_value` (`allocated_payment_value`). |

---

## 3. Consistent Business Metric Definitions

- **Valid / Completed Order (`is_valid_order = 1`):** Any order where `LOWER(order_status) NOT IN ('canceled', 'unavailable')`.
- **Order-Level Revenue:** `SUM(fact_orders.total_payment_value)` for `is_valid_order = 1`.
- **Category / Seller Revenue:** `SUM(fact_order_items.allocated_payment_value)` for `is_valid_order = 1` (guarantees zero double-counting on multi-item, multi-payment orders).
- **Average Order Value (AOV):** `SUM(total_payment_value) / NULLIF(COUNT(order_id), 0)` on `fact_orders` (`is_valid_order = 1`).
- **Installment Adoption %:** Share of valid orders with `max_installments > 1`.
- **Repeat Purchase Rate:** `%` of `customer_unique_id` values with `COUNT(DISTINCT order_id) > 1` among valid orders.
- **6-Month Customer Retention Rate:** `%` of `customer_unique_id` values placing at least one additional valid order strictly after `first_order` and before `DATE_ADD(first_order, INTERVAL 6 MONTH)`.
- **Profit / Gross Margin:** **Not calculated** because product cost (`COGS`) is not present in the dataset.
