# Power BI Dashboard Build Guide (Verified MySQL Import Model)

Power BI Desktop is installed on your machine (`PBIDesktopStore.exe`). Because `.pbix` is a proprietary binary format, build the report interactively in Power BI Desktop using this verified blueprint and save it to `dashboards/ecommerce_bi.pbix`.

---

## 1. Connect Power BI Desktop to MySQL (Import Mode)

1. Open **Power BI Desktop**.
2. Click **Get Data** $\rightarrow$ **Database** $\rightarrow$ **MySQL database**.
   *(If prompted for a MySQL connector, install the official [MySQL Connector/NET](https://dev.mysql.com/downloads/connector/net/) and restart Power BI Desktop.)*
3. Enter:
   - **Server:** `localhost`
   - **Database:** `ecommerce`
   - **Data Connectivity Mode:** **Import** *(recommended for instant in-memory VertiPaq performance; avoids re-running SQL views on every slicer click).*
4. Select **Database** credentials: User `root`, Password = your MySQL password.
5. In the Navigator, select these tables/views and click **Load**:
   - **Dimensions:** `dim_date`, `dim_customers`, `dim_products`, `dim_sellers`
   - **Facts:** `fact_orders`, `fact_order_items`, `payments`
   - **Pre-Aggregated BI Views (`sql/powerbi_views.sql`):** `vw_bi_rfm_customers`, `vw_bi_cohort_retention`

---

## 2. Data Model & Table Relationships

Go to **Model View** and configure **Single-direction (1-to-Many)** relationships:

| From (Many) | Column | To (One) | Column | Cardinality |
|---|---|---|---|---|
| `fact_orders` | `order_date_key` | `dim_date` | `date_key` | Many-to-One (`*:1`) |
| `fact_orders` | `customer_id` | `dim_customers` | `customer_id` | Many-to-One (`*:1`) |
| `fact_order_items` | `product_id` | `dim_products` | `product_id` | Many-to-One (`*:1`) |
| `fact_order_items` | `seller_id` | `dim_sellers` | `seller_id` | Many-to-One (`*:1`) |
| `fact_order_items` | `order_date_key` | `dim_date` | `date_key` | Many-to-One (`*:1`) |
| `fact_order_items` | `customer_id` | `dim_customers` | `customer_id` | Many-to-One (`*:1`) |
| `payments` | `order_id` | `fact_orders` | `order_id` | Many-to-One (`*:1`) |

> **Important:** Do **not** activate a direct relationship between `fact_orders` and `fact_order_items` if both already link to `dim_date` and `dim_customers` (to avoid ambiguous filter paths). Always use `fact_orders` for order/customer KPIs and `fact_order_items` for product/seller KPIs. Mark `dim_date` as the **Date Table** (`Table tools` $\rightarrow$ `Mark as date table` $\rightarrow$ `date_key`).

---

## 3. Verified DAX Measures

Create a `_Measures` table (`Home` $\rightarrow$ `Enter Data` $\rightarrow$ name it `_Measures`) and add these measures:

```dax
-- Core Order KPIs (from fact_orders)
Total Revenue =
CALCULATE(
    SUM(fact_orders[total_payment_value]),
    fact_orders[is_valid_order] = 1
)

Total Orders =
CALCULATE(
    COUNTROWS(fact_orders),
    fact_orders[is_valid_order] = 1
)

Unique Customers =
CALCULATE(
    DISTINCTCOUNT(fact_orders[customer_unique_id]),
    fact_orders[is_valid_order] = 1
)

Average Order Value =
DIVIDE([Total Revenue], [Total Orders], 0)

-- Equivalent-Period YoY Growth (prevents partial-year vs full-year bias)
Revenue PY Equivalent =
VAR MaxDataDate = CALCULATE(MAX(fact_orders[order_purchase_timestamp]), ALL(fact_orders))
VAR CurrentPeriodDates =
    FILTER(
        VALUES(dim_date[date_key]),
        dim_date[date_key] <= DATE(YEAR(MAX(dim_date[date_key])), MONTH(MaxDataDate), DAY(MaxDataDate))
    )
RETURN
CALCULATE(
    [Total Revenue],
    SAMEPERIODLASTYEAR(CurrentPeriodDates)
)

YoY Revenue Growth % =
DIVIDE([Total Revenue] - [Revenue PY Equivalent], [Revenue PY Equivalent], 0)

-- Customer Repeat Behaviour
Repeat Customers =
COUNTROWS(
    FILTER(
        VALUES(fact_orders[customer_unique_id]),
        CALCULATE([Total Orders]) > 1
    )
)

Repeat Purchase Rate % =
DIVIDE([Repeat Customers], [Unique Customers], 0)

-- Product & Seller Revenue (grain-safe from fact_order_items)
Allocated Item Revenue =
CALCULATE(
    SUM(fact_order_items[allocated_payment_value]),
    fact_order_items[is_valid_order] = 1
)

Units Sold =
CALCULATE(
    COUNTROWS(fact_order_items),
    fact_order_items[is_valid_order] = 1
)

-- Payment & Delivery KPIs
Installment Order % =
DIVIDE(
    CALCULATE(
        COUNTROWS(fact_orders),
        fact_orders[is_valid_order] = 1,
        fact_orders[max_installments] > 1
    ),
    CALCULATE(
        COUNTROWS(fact_orders),
        fact_orders[is_valid_order] = 1,
        fact_orders[payment_count] > 0
    ),
    0
)

Avg Delivery Days =
CALCULATE(
    AVERAGE(fact_orders[delivery_days]),
    fact_orders[is_valid_order] = 1,
    NOT(ISBLANK(fact_orders[delivery_days]))
)

Late Delivery % =
DIVIDE(
    CALCULATE(
        SUM(fact_orders[is_late_delivery]),
        fact_orders[is_valid_order] = 1,
        NOT(ISBLANK(fact_orders[delivery_days]))
    ),
    CALCULATE(
        COUNTROWS(fact_orders),
        fact_orders[is_valid_order] = 1,
        NOT(ISBLANK(fact_orders[delivery_days]))
    ),
    0
)
```

---

## 4. Dashboard Layout (4 Pages)

### Page 1: Executive Overview
- **Top Slicers:** Year (`dim_date[year_num]`), Customer State (`dim_customers[customer_state]`).
- **KPI Cards (Top Row):** `Total Revenue`, `Total Orders`, `Average Order Value`, `YoY Revenue Growth %` (equivalent period), `Repeat Purchase Rate %`.
- **Visuals:**
  - **Line & Clustered Column Chart:** Monthly Revenue (`Total Revenue`) & Order Volume (`Total Orders`) by `dim_date[year_month_str]`.
  - **Filled Map / Horizontal Bar:** Revenue by `dim_customers[customer_state]`.
  - **Top 5 Bar Chart:** `Allocated Item Revenue` by `dim_products[product_category]`.

### Page 2: Customer Analytics
- **KPI Cards:** `Unique Customers`, `Repeat Customers`, `Repeat Purchase Rate %`.
- **Visuals:**
  - **Treemap / Bar Chart:** Customer Count & Total Spend by `vw_bi_rfm_customers[rfm_segment]`.
  - **Matrix (Heatmap):** `vw_bi_cohort_retention` (`cohort_month` rows, `months_since_first` columns, `retention_pct` values with conditional color scale).
  - **Table:** Top 10 Customers by Historical Spend (`customer_unique_id`, `frequency`, `monetary`).

### Page 3: Product & Seller Analytics
- **KPI Cards:** `Allocated Item Revenue`, `Units Sold`, Distinct Sellers (`DISTINCTCOUNT(fact_order_items[seller_id])`).
- **Visuals:**
  - **Horizontal Bar Chart:** Top 15 Categories by `Allocated Item Revenue`.
  - **Scatter Plot:** Avg Price (`AVERAGE(fact_order_items[price])`) vs. `Units Sold` by `dim_products[product_category]`.
  - **Table / Bar Chart:** Top 10 Sellers by `Allocated Item Revenue` (`dim_sellers[seller_id]`, `seller_state`, `Units Sold`, `Allocated Item Revenue`).

### Page 4: Payment & Delivery Analytics
- **KPI Cards:** `Installment Order %`, `Avg Delivery Days`, `Late Delivery %`.
- **Visuals:**
  - **Donut / Bar Chart:** Total Payment Value by `payments[payment_type]` (filtered to valid orders).
  - **Bar Chart:** `Late Delivery %` and `Avg Delivery Days` by `dim_customers[customer_state]`.
  - **Column Chart:** Orders by `fact_orders[max_installments]`.

---

## 5. MySQL Verification Benchmarks (Cross-Check Your Dashboard)

When all slicers are cleared, your Power BI cards must match these verified MySQL numbers:

| KPI | Verified MySQL Value |
|---|---|
| **Total Valid Revenue** | **R$ 15,739,137.01** |
| **Total Valid Orders** | **98,207** |
| **Unique Customers** | **94,990** |
| **Average Order Value (AOV)** | **R$ 160.26** |
| **Allocated Item Revenue (`fact_order_items`)** | **R$ 15,738,221.95** |
| **Repeat Purchase Rate** | **3.04%** (`2,888` repeat customers) |
| **Installment Order % (`> 1` installment)** | **51.51%** |
| **Equivalent-Period YoY Revenue Growth (Jan 1 – Oct 17, 2018 vs. 2017)** | **+82.27%** (`8,594,831.98` vs. `4,715,474.53`) |
| **Equivalent-Period YoY Orders Growth (Jan 1 – Oct 17, 2018 vs. 2017)** | **+82.95%** (`53,532` vs. `29,261`) |
