-- ============================================================================
-- Olist Brazilian E-Commerce Full-Stack Analytics Warehouse (SQLite Star Schema)
-- Prevents classic multi-table SQL fan-out by pre-aggregating items, payments,
-- and reviews at order_id grain before joining dimensions.
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_orders_id ON raw_orders(order_id);
CREATE INDEX IF NOT EXISTS idx_orders_cust ON raw_orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_items_order ON raw_order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_items_prod ON raw_order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_items_seller ON raw_order_items(seller_id);
CREATE INDEX IF NOT EXISTS idx_pay_order ON raw_order_payments(order_id);
CREATE INDEX IF NOT EXISTS idx_rev_order ON raw_order_reviews(order_id);
CREATE INDEX IF NOT EXISTS idx_cust_id ON raw_customers(customer_id);
CREATE INDEX IF NOT EXISTS idx_prod_id ON raw_products(product_id);
CREATE INDEX IF NOT EXISTS idx_sell_id ON raw_sellers(seller_id);

-- 1. Data Quality Audit Summary across all 8 relational tables
DROP VIEW IF EXISTS v_data_qa_audit;
CREATE VIEW v_data_qa_audit AS
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS total_orders_raw,
    (SELECT COUNT(*) FROM raw_orders WHERE order_status = 'delivered') AS delivered_orders,
    (SELECT COUNT(*) FROM raw_orders WHERE order_status IN ('canceled', 'unavailable')) AS canceled_or_unavailable,
    (SELECT COUNT(*) FROM raw_orders WHERE order_status = 'delivered' AND (order_delivered_customer_date IS NULL OR TRIM(order_delivered_customer_date) = '')) AS delivered_missing_date,
    (SELECT COUNT(*) FROM raw_customers) AS total_customer_order_keys,
    (SELECT COUNT(DISTINCT customer_unique_id) FROM raw_customers) AS unique_real_customers,
    (SELECT COUNT(*) FROM raw_order_items) AS total_order_item_lines,
    (SELECT COUNT(*) FROM raw_sellers) AS total_sellers,
    (SELECT COUNT(*) FROM raw_products) AS total_products,
    (SELECT COUNT(*) FROM raw_products p LEFT JOIN raw_category_translation t ON p.product_category_name = t.product_category_name WHERE p.product_category_name IS NOT NULL AND t.product_category_name_english IS NULL) AS untranslated_category_products,
    (SELECT COUNT(*) FROM (SELECT order_id FROM raw_order_reviews GROUP BY order_id HAVING COUNT(*) > 1)) AS multi_review_orders;

-- 2. Dimension: Products (English normalized category)
DROP VIEW IF EXISTS dim_products;
CREATE VIEW dim_products AS
SELECT
    p.product_id,
    COALESCE(
        NULLIF(TRIM(t.product_category_name_english), ''),
        CASE
            WHEN p.product_category_name = 'portateis_cozinha_e_preparadores_de_alimentos' THEN 'kitchen_appliances'
            WHEN p.product_category_name = 'pc_gamer' THEN 'pc_gamer'
            ELSE 'other_uncategorized'
        END
    ) AS category_en,
    COALESCE(CAST(p.product_photos_qty AS REAL), 1.0) AS product_photos_qty,
    COALESCE(CAST(p.product_weight_g AS REAL), 0.0) AS product_weight_g,
    COALESCE(CAST(p.product_description_lenght AS REAL), 0.0) AS product_desc_len,
    COALESCE(CAST(p.product_length_cm AS REAL) * CAST(p.product_height_cm AS REAL) * CAST(p.product_width_cm AS REAL), 0.0) AS product_volume_cm3
FROM raw_products p
LEFT JOIN raw_category_translation t
    ON p.product_category_name = t.product_category_name;

-- 3. Pre-aggregated Order Items at order_id grain (eliminates fan-out)
DROP VIEW IF EXISTS stg_order_items_agg;
CREATE VIEW stg_order_items_agg AS
SELECT
    oi.order_id,
    COUNT(*) AS item_count,
    COUNT(DISTINCT oi.seller_id) AS unique_sellers,
    COUNT(DISTINCT oi.product_id) AS unique_products,
    ROUND(SUM(CAST(oi.price AS REAL)), 2) AS items_revenue,
    ROUND(SUM(CAST(oi.freight_value AS REAL)), 2) AS freight_total,
    MIN(oi.product_id) AS primary_product_id,
    MIN(oi.seller_id) AS primary_seller_id,
    MAX(oi.shipping_limit_date) AS max_shipping_limit_date
FROM raw_order_items oi
GROUP BY oi.order_id;

-- 4. Pre-aggregated Payments at order_id grain
DROP VIEW IF EXISTS stg_payments_agg;
CREATE VIEW stg_payments_agg AS
SELECT
    order_id,
    COUNT(*) AS payment_tx_count,
    ROUND(SUM(CAST(payment_value AS REAL)), 2) AS payment_total,
    MAX(CAST(payment_installments AS INTEGER)) AS max_installments,
    MIN(payment_type) AS primary_payment_type
FROM raw_order_payments
GROUP BY order_id;

-- 5. Pre-aggregated Reviews at order_id grain (resolves duplicate reviews cleanly)
DROP VIEW IF EXISTS stg_reviews_agg;
CREATE VIEW stg_reviews_agg AS
SELECT
    order_id,
    COUNT(*) AS review_count,
    ROUND(AVG(CAST(review_score AS REAL)), 2) AS review_score,
    MAX(CASE WHEN review_comment_message IS NOT NULL AND LENGTH(TRIM(review_comment_message)) > 0 THEN 1 ELSE 0 END) AS has_review_comment
FROM raw_order_reviews
GROUP BY order_id;

-- 6. CORE STAR SCHEMA FACT VIEW: 1 row per delivered order with valid dates & review
DROP VIEW IF EXISTS fact_orders_enriched;
CREATE VIEW fact_orders_enriched AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    s.seller_id AS primary_seller_id,
    s.seller_state,
    CASE WHEN c.customer_state = s.seller_state THEN 1 ELSE 0 END AS is_same_state,
    dp.category_en,
    dp.product_photos_qty,
    dp.product_weight_g,
    dp.product_desc_len,
    dp.product_volume_cm3,
    o.order_purchase_timestamp,
    substr(o.order_purchase_timestamp, 1, 7) AS order_month,
    substr(o.order_purchase_timestamp, 1, 10) AS order_date,
    CAST(strftime('%w', o.order_purchase_timestamp) AS INTEGER) AS purchase_dow,
    CAST(strftime('%H', o.order_purchase_timestamp) AS INTEGER) AS purchase_hour,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    oi.item_count,
    oi.unique_sellers,
    oi.unique_products,
    oi.items_revenue,
    oi.freight_total,
    ROUND(oi.items_revenue + oi.freight_total, 2) AS gross_order_value,
    ROUND(oi.freight_total / NULLIF(oi.items_revenue, 0), 4) AS freight_ratio,
    COALESCE(pay.payment_total, oi.items_revenue + oi.freight_total) AS payment_total,
    COALESCE(pay.max_installments, 1) AS max_installments,
    COALESCE(pay.primary_payment_type, 'unknown') AS primary_payment_type,
    COALESCE(pay.payment_tx_count, 1) AS payment_tx_count,
    -- Supply-Chain Lead Times (in days)
    ROUND(julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp), 2) AS actual_delivery_days,
    ROUND(julianday(o.order_estimated_delivery_date) - julianday(o.order_purchase_timestamp), 2) AS estimated_delivery_days,
    ROUND(julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date), 2) AS delivery_delay_days,
    ROUND(julianday(o.order_delivered_carrier_date) - julianday(o.order_purchase_timestamp), 2) AS seller_dispatch_days,
    ROUND(julianday(o.order_delivered_customer_date) - julianday(o.order_delivered_carrier_date), 2) AS carrier_transit_days,
    CASE WHEN julianday(o.order_delivered_customer_date) > julianday(o.order_estimated_delivery_date) THEN 1 ELSE 0 END AS is_late_delivery,
    rev.review_score,
    rev.has_review_comment,
    CASE WHEN rev.review_score <= 2.0 THEN 1 ELSE 0 END AS is_bad_review
FROM raw_orders o
INNER JOIN stg_order_items_agg oi ON o.order_id = oi.order_id
INNER JOIN stg_reviews_agg rev ON o.order_id = rev.order_id
LEFT JOIN stg_payments_agg pay ON o.order_id = pay.order_id
LEFT JOIN raw_customers c ON o.customer_id = c.customer_id
LEFT JOIN dim_products dp ON oi.primary_product_id = dp.product_id
LEFT JOIN raw_sellers s ON oi.primary_seller_id = s.seller_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND TRIM(o.order_delivered_customer_date) <> ''
  AND o.order_estimated_delivery_date IS NOT NULL
  AND TRIM(o.order_estimated_delivery_date) <> '';

-- 7. Monthly Executive KPIs with SQL Window Functions (MoM Growth & 3M Rolling GMV)
DROP VIEW IF EXISTS v_monthly_executive_kpis;
CREATE VIEW v_monthly_executive_kpis AS
WITH monthly AS (
    SELECT
        order_month,
        COUNT(*) AS delivered_orders,
        COUNT(DISTINCT customer_unique_id) AS unique_customers,
        ROUND(SUM(gross_order_value), 2) AS gmv_brl,
        ROUND(SUM(items_revenue), 2) AS product_rev_brl,
        ROUND(SUM(freight_total), 2) AS freight_brl,
        ROUND(AVG(gross_order_value), 2) AS avg_order_value,
        ROUND(AVG(actual_delivery_days), 2) AS avg_delivery_days,
        ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_pct,
        ROUND(AVG(review_score), 3) AS avg_review_score,
        ROUND(100.0 * AVG(is_bad_review), 2) AS bad_review_pct
    FROM fact_orders_enriched
    GROUP BY order_month
)
SELECT
    m.*,
    ROUND(
        100.0 * (m.gmv_brl - LAG(m.gmv_brl) OVER (ORDER BY m.order_month))
        / NULLIF(LAG(m.gmv_brl) OVER (ORDER BY m.order_month), 0),
        2
    ) AS mom_gmv_growth_pct,
    ROUND(
        AVG(m.gmv_brl) OVER (ORDER BY m.order_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
        2
    ) AS gmv_3m_rolling_avg
FROM monthly m
ORDER BY m.order_month;

-- 8. Category Performance & Pareto Revenue Share (SQL Window Functions)
DROP VIEW IF EXISTS v_category_performance;
CREATE VIEW v_category_performance AS
WITH cat AS (
    SELECT
        category_en,
        COUNT(*) AS orders,
        ROUND(SUM(gross_order_value), 2) AS gmv_brl,
        ROUND(AVG(gross_order_value), 2) AS avg_order_value,
        ROUND(AVG(freight_ratio) * 100.0, 2) AS avg_freight_ratio_pct,
        ROUND(AVG(actual_delivery_days), 2) AS avg_delivery_days,
        ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_pct,
        ROUND(AVG(review_score), 3) AS avg_review_score,
        ROUND(100.0 * AVG(is_bad_review), 2) AS bad_review_pct
    FROM fact_orders_enriched
    GROUP BY category_en
)
SELECT
    c.*,
    ROUND(100.0 * c.gmv_brl / SUM(c.gmv_brl) OVER (), 2) AS gmv_share_pct,
    ROUND(100.0 * SUM(c.gmv_brl) OVER (ORDER BY c.gmv_brl DESC ROWS UNBOUNDED PRECEDING) / SUM(c.gmv_brl) OVER (), 2) AS cum_gmv_share_pct
FROM cat c
ORDER BY c.gmv_brl DESC;

-- 9. State Logistics SLA Performance
DROP VIEW IF EXISTS v_state_logistics_sla;
CREATE VIEW v_state_logistics_sla AS
SELECT
    customer_state,
    COUNT(*) AS orders,
    ROUND(SUM(gross_order_value), 2) AS gmv_brl,
    ROUND(AVG(actual_delivery_days), 2) AS avg_delivery_days,
    ROUND(AVG(delivery_delay_days), 2) AS avg_delay_vs_est_days,
    ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_pct,
    ROUND(100.0 * AVG(is_same_state), 2) AS same_state_pct,
    ROUND(AVG(freight_ratio) * 100.0, 2) AS avg_freight_ratio_pct,
    ROUND(AVG(review_score), 3) AS avg_review_score,
    ROUND(100.0 * AVG(is_bad_review), 2) AS bad_review_pct
FROM fact_orders_enriched
GROUP BY customer_state
ORDER BY orders DESC;

-- 10. Seller Pareto Scorecard (Min 20 delivered orders)
DROP VIEW IF EXISTS v_seller_pareto_scorecard;
CREATE VIEW v_seller_pareto_scorecard AS
WITH sell AS (
    SELECT
        primary_seller_id AS seller_id,
        seller_state,
        COUNT(*) AS orders,
        ROUND(SUM(gross_order_value), 2) AS gmv_brl,
        ROUND(AVG(seller_dispatch_days), 2) AS avg_dispatch_days,
        ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_pct,
        ROUND(AVG(review_score), 3) AS avg_review_score,
        ROUND(100.0 * AVG(is_bad_review), 2) AS bad_review_pct
    FROM fact_orders_enriched
    GROUP BY primary_seller_id, seller_state
    HAVING COUNT(*) >= 20
)
SELECT
    s.*,
    NTILE(5) OVER (ORDER BY s.gmv_brl DESC) AS gmv_quintile,
    ROUND(100.0 * SUM(s.gmv_brl) OVER (ORDER BY s.gmv_brl DESC ROWS UNBOUNDED PRECEDING) / SUM(s.gmv_brl) OVER (), 2) AS cum_gmv_pct
FROM sell s
ORDER BY s.gmv_brl DESC;

-- 11. True Customer RFM Base (Grouped by customer_unique_id, NOT order-level customer_id!)
DROP VIEW IF EXISTS v_customer_rfm_base;
CREATE VIEW v_customer_rfm_base AS
WITH ref AS (
    SELECT MAX(order_purchase_timestamp) AS max_ts FROM fact_orders_enriched
)
SELECT
    f.customer_unique_id,
    MAX(f.customer_state) AS customer_state,
    ROUND(julianday((SELECT max_ts FROM ref)) - julianday(MAX(f.order_purchase_timestamp)), 1) AS recency_days,
    COUNT(DISTINCT f.order_id) AS frequency_orders,
    ROUND(SUM(f.gross_order_value), 2) AS monetary_brl,
    ROUND(AVG(f.review_score), 2) AS avg_review_score,
    MAX(f.is_late_delivery) AS ever_had_late_delivery
FROM fact_orders_enriched f
GROUP BY f.customer_unique_id;
