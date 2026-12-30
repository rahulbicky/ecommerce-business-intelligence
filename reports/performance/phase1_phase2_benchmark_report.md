# Phase 1 & Phase 2 Performance Benchmark Report

Measured on local MySQL 8.0.45 (`ecommerce_readonly`) + FastAPI `TestClient` with SQLAlchemy `QueuePool` and `TTLCache`.

## 1. Before-vs-After Latency Summary

| Workload | Endpoint | Orig SQL Median (ms) | Opt SQL Median (ms) | Uncached API Median / p95 (ms) | Cached API Median / p95 (ms) | SQL Speedup | Cached Speedup |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Executive KPIs | `/api/v1/executive/kpis` | 11,767.21 (n=2) | 1,338.78 (n=10) | 3.65 / 26.67 | 2.94 / 3.28 | 88.62% | 99.98% |
| Top 10 Categories | `/api/v1/executive/top-categories?limit=10` | 10,000.21 (n=2) | 1,734.21 (n=10) | 4.19 / 13.47 | 2.80 / 4.09 | 82.66% | 99.97% |
| Cohort Retention | `/api/v1/customers/cohort-retention?limit=200` | 24,379.63 (n=2) | 1.47 (n=10) | 6.42 / 8.65 | 4.16 / 5.90 | 99.99% | 99.98% |
| Seller Performance Top 10 | `/api/v1/sellers/performance?limit=10` | 8,488.10 (n=2) | 1,768.11 (n=10) | 3.78 / 12.68 | 2.85 / 4.26 | 79.17% | 99.97% |

## 2. EXPLAIN ANALYZE Comparison (`COUNT(*)` on Valid Orders)

### Original View (`fact_orders`)
```text
-> Aggregate: count(0)  (cost=169e+12 rows=1) (actual time=10221..10221 rows=1 loops=1)
    -> Nested loop left join  (cost=84.6e+12 rows=846e+12) (actual time=3211..10168 rows=98207 loops=1)
        -> Nested loop left join  (cost=861e+6 rows=8.6e+9) (actual time=1687..7363 rows=98207 loops=1)
            -> Nested loop left join  (cost=134271 rows=86017) (actual time=5.52..4306 rows=98207 loops=1)
                -> Nested loop inner join  (cost=39653 rows=86017) (actual time=4.83..3463 rows=98207 loops=1)
                    -> Covering index scan on c using idx_customers_unique_id  (cost=9021 rows=86017) (actual time=3.79..732 rows=99441 loops=1)
                    -> Filter: ((case when (lower(o.order_status) not in ('canceled','unavailable')) then 1 else 0 end) = 1)  (cost=0.256 rows=1) (actual time=0.0226..0.0266 rows=0.988 loops=99441)
                        -> Index lookup on o using idx_orders_customer_id (customer_id=c.customer_id)  (cost=0.256 rows=1) (actual time=0.0199..0.0238 rows=1 loops=99441)
                -> Single-row covering index lookup on d using PRIMARY (order_id=o.order_id)  (cost=1 rows=1) (actual time=0.00774..0.00774 rows=0 loops=98207)
            -> Index lookup on op using <auto_key0> (order_id=o.order_id)  (cost=30588..30590 rows=10) (actual time=0.0296..0.0304 rows=1 loops=98207)
                -> Materialize CTE order_payments  (cost=30588..30588 rows=99998) (actual time=1681..1681 rows=99440 loops=1)
                    -> Group aggregate: sum(payments.payment_value), max(payments.payment_installments), count(0), min(payments.payment_type)  (cost=20588 rows=99998) (actual time=2.47..737 rows=99440 loops=1)
                        -> Index scan on payments using PRIMARY  (cost=10588 rows=99998) (actual time=2.45..480 rows=103886 loops=1)
        -> Index lookup on oit using <auto_key0> (order_id=o.order_id)  (cost=32438..32441 rows=10) (actual time=0.0267..0.0275 rows=1 loops=98207)
            -> Materialize CTE order_item_totals  (cost=32438..32438 rows=98385) (actual time=1524..1524 rows=98666 loops=1)
                -> Group aggregate: sum((order_items.price + order_items.freight_value)), sum(order_items.freight_value), sum(order_items.price), count(0)  (cost=22600 rows=98385) (actual time=2.62..569 rows=98666 loops=1)
                    -> Index scan on order_items using PRIMARY  (cost=11432 rows=111672) (actual time=2.6..240 rows=112650 loops=1)

```

### Optimized Materialized Table (`wh_fact_orders`)
```text
-> Aggregate: count(0)  (cost=10728 rows=1) (actual time=156..156 rows=1 loops=1)
    -> Covering index lookup on wh_fact_orders using idx_wh_fo_valid_date (is_valid_order=1)  (cost=6088 rows=46400) (actual time=0.583..146 rows=98207 loops=1)

```