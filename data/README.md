# Dataset Download & Placement Instructions

This repository does **not** commit raw CSV files (see `.gitignore`).

## Official Dataset Source

- **Dataset:** Brazilian E-Commerce Public Dataset by Olist
- **Official Source:** [Kaggle — Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)

## Supported Filenames

Place the downloaded CSVs in `data/`. The ETL pipeline (`scripts/load_csv_to_mysql.py`) automatically discovers **either** the official Kaggle Olist filenames or the simplified names:

| Logical Table | Simplified Filename | Official Olist Filename | Required? |
|---|---|---|---|
| `customers` | `customers.csv` | `olist_customers_dataset.csv` | Yes |
| `orders` | `orders.csv` | `olist_orders_dataset.csv` | Yes |
| `order_items` | `order_items.csv` | `olist_order_items_dataset.csv` | Yes |
| `products` | `products.csv` | `olist_products_dataset.csv` | Yes |
| `sellers` | `sellers.csv` | `olist_sellers_dataset.csv` | Yes |
| `payments` | `payments.csv` | `olist_order_payments_dataset.csv` | Yes |
| `delivery` | `delivery.csv` | *(derived from `orders` if omitted)* | Optional |

> **Column Normalization:** `scripts/load_csv_to_mysql.py` automatically maps Olist's `product_category_name` $\rightarrow$ `product_category`, `product_name_lenght` $\rightarrow$ `product_name_length`, and `product_description_lenght` $\rightarrow$ `product_description_length`.
