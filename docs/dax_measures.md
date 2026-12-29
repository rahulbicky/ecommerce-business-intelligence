# Verified DAX Measures Reference (`_Measures`)

All 22 DAX measures are dynamically calculated from the imported MySQL dimensional views (`fact_orders`, `fact_order_items`, `payments`, `dim_date`, `dim_products`, `dim_sellers`, `vw_bi_rfm_customers`, `vw_bi_cohort_retention`). Currency values use Brazilian Real (`BRL`).

| # | Measure | Table Source | Format | Verified Benchmark (Unfiltered) |
|---|---|---|---|---|
| 1 | `Total Revenue` | `fact_orders` | `R$ #,##0.00` | `R$ 15,739,137.01` |
| 2 | `Total Orders` | `fact_orders` | `#,##0` | `98,207` |
| 3 | `Unique Customers` | `fact_orders` | `#,##0` | `94,990` |
| 4 | `Average Order Value` | `_Measures` | `R$ #,##0.00` | `R$ 160.26` |
| 5 | `Total Products Sold` | `fact_order_items` | `#,##0` | `112,101` (valid order items) |
| 6 | `Total Sellers` | `fact_order_items` | `#,##0` | `3,053` (active valid sellers) |
| 7 | `Monthly Revenue` | `fact_orders` | `R$ #,##0.00` | Varies by `dim_date[year_month_str]` |
| 8 | `Monthly Orders` | `fact_orders` | `#,##0` | Varies by `dim_date[year_month_str]` |
| 9 | `MoM Revenue Growth` | `dim_date` | `0.00%` | Month-over-Month % |
| 10 | `Equivalent-Period YoY Revenue Growth` | `dim_date` | `0.00%` | `+81.79%` (full-day `DATE` grain Jan 1–Oct 17; `+82.27%` at `17:30:18` timestamp grain) |
| 11 | `Repeat Customers` | `fact_orders` | `#,##0` | `2,888` |
| 12 | `Repeat Purchase Rate` | `_Measures` | `0.00%` | `3.04%` |
| 13 | `Customer Lifetime Value` | `_Measures` | `R$ #,##0.00` | `R$ 165.69` (historical spend proxy) |
| 14 | `Customer Retention Rate` | `vw_bi_cohort_retention` | `0.00%` | Cohort-month retention % |
| 15 | `Installment Order Percentage` | `fact_orders` | `0.00%` | `51.51%` |
| 16 | `Average Delivery Days` | `fact_orders` | `0.00` | `12.50` days |
| 17 | `Late Delivery Rate` | `fact_orders` | `0.00%` | `8.11%` |
| 18 | `On-Time Delivery Rate` | `_Measures` | `0.00%` | `91.89%` (`1 - [Late Delivery Rate]`) |
| 19 | `Allocated Item Revenue` | `fact_order_items` | `R$ #,##0.00` | `R$ 15,738,221.95` |
| 20 | `Revenue by Product Category` | `fact_order_items` | `R$ #,##0.00` | Top: `BELEZA_SAUDE` (`R$ 1,437,615.61`) |
| 21 | `Revenue by Seller` | `fact_order_items` | `R$ #,##0.00` | Top: `4869f7...` (`R$ 249,393.43`) |
| 22 | `Revenue by Payment Method` | `payments` + `fact_orders` | `R$ #,##0.00` | Top: `credit_card` (`R$ 12,350,042.56`) |
