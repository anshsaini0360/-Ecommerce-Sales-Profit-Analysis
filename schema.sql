-- Schema for the e-commerce sales and profit analysis (SQLite).
-- A small star schema: order_items is the fact table; customers, products and
-- orders describe it; returns lists orders that came back.

DROP VIEW  IF EXISTS sales_enriched;
DROP TABLE IF EXISTS returns;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id   TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    segment       TEXT NOT NULL,          -- Consumer, Corporate, Home Office
    region        TEXT NOT NULL,          -- North, South, East, West
    city          TEXT NOT NULL,
    signup_date   TEXT NOT NULL
);

CREATE TABLE products (
    product_id   TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,           -- Technology, Furniture, Office Supplies
    sub_category TEXT NOT NULL,
    list_price   REAL NOT NULL,
    unit_cost    REAL NOT NULL
);

CREATE TABLE orders (
    order_id    TEXT PRIMARY KEY,
    order_date  TEXT NOT NULL,            -- 'YYYY-MM-DD'
    ship_date   TEXT,
    ship_mode   TEXT NOT NULL,
    customer_id TEXT NOT NULL REFERENCES customers (customer_id)
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      TEXT    NOT NULL REFERENCES orders (order_id),
    product_id    TEXT    NOT NULL REFERENCES products (product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    REAL    NOT NULL,       -- list price at the time of sale
    discount_pct  INTEGER NOT NULL CHECK (discount_pct BETWEEN 0 AND 100),
    sales         REAL    NOT NULL,       -- quantity * unit_price * (1 - discount)
    cost          REAL    NOT NULL,       -- quantity * unit cost
    profit        REAL    NOT NULL        -- sales - cost (negative = loss)
);

CREATE TABLE returns (
    order_id    TEXT PRIMARY KEY REFERENCES orders (order_id),
    return_date TEXT NOT NULL,
    reason      TEXT NOT NULL
);

CREATE INDEX idx_orders_date    ON orders (order_date);
CREATE INDEX idx_orders_cust    ON orders (customer_id);
CREATE INDEX idx_items_order    ON order_items (order_id);
CREATE INDEX idx_items_product  ON order_items (product_id);

-- One flat view so every analysis query stays short.
CREATE VIEW sales_enriched AS
SELECT
    oi.order_item_id,
    oi.order_id,
    o.order_date,
    strftime('%Y', o.order_date)                                    AS year,
    strftime('%Y-%m', o.order_date)                                 AS month,
    'Q' || ((CAST(strftime('%m', o.order_date) AS INTEGER) + 2) / 3) AS quarter,
    o.ship_mode,
    CAST(julianday(o.ship_date) - julianday(o.order_date) AS INTEGER) AS ship_days,
    c.customer_id,
    c.segment,
    c.region,
    c.city,
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    oi.quantity,
    oi.discount_pct,
    CASE WHEN oi.discount_pct = 0  THEN '0%'
         WHEN oi.discount_pct <= 10 THEN '1-10%'
         WHEN oi.discount_pct <= 20 THEN '11-20%'
         ELSE '21%+' END                                            AS discount_band,
    oi.sales,
    oi.cost,
    oi.profit,
    CASE WHEN oi.profit < 0 THEN 1 ELSE 0 END                       AS is_loss,
    CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END              AS is_returned
FROM order_items oi
JOIN orders    o ON o.order_id    = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products  p ON p.product_id  = oi.product_id
LEFT JOIN returns r ON r.order_id = oi.order_id;
