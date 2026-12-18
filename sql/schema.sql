-- =====================================================================
-- E-commerce Sales Analysis - database schema
-- Works on MySQL 8 and on SQLite (the pipeline uses SQLite so that the
-- project runs anywhere without installing a database server).
-- =====================================================================

DROP VIEW  IF EXISTS sales_fact;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id    VARCHAR(10)  PRIMARY KEY,
    customer_name  VARCHAR(100) NOT NULL,
    city           VARCHAR(50)  NOT NULL,
    state          VARCHAR(50)  NOT NULL,
    signup_date    DATE         NOT NULL,
    email          VARCHAR(120),
    has_email      INT          NOT NULL
);

CREATE TABLE products (
    product_id    VARCHAR(10)   PRIMARY KEY,
    product_name  VARCHAR(100)  NOT NULL,
    category      VARCHAR(50)   NOT NULL,
    unit_price    DECIMAL(10,2) NOT NULL,
    unit_cost     DECIMAL(10,2) NOT NULL
);

CREATE TABLE orders (
    order_id        VARCHAR(10)   PRIMARY KEY,
    customer_id     VARCHAR(10)   NOT NULL,
    order_date      DATE          NOT NULL,
    payment_method  VARCHAR(30)   NOT NULL,
    order_status    VARCHAR(20)   NOT NULL,   -- Delivered / Returned / Cancelled
    shipping_fee    DECIMAL(8,2)  NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE order_items (
    order_item_id  VARCHAR(10)   PRIMARY KEY,
    order_id       VARCHAR(10)   NOT NULL,
    product_id     VARCHAR(10)   NOT NULL,
    quantity       INT           NOT NULL,
    unit_price     DECIMAL(10,2) NOT NULL,   -- price at the time of the order
    discount_pct   INT           NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders (order_id),
    FOREIGN KEY (product_id) REFERENCES products (product_id)
);

CREATE INDEX idx_orders_date     ON orders (order_date);
CREATE INDEX idx_orders_customer ON orders (customer_id);
CREATE INDEX idx_items_order     ON order_items (order_id);
CREATE INDEX idx_items_product   ON order_items (product_id);

-- ---------------------------------------------------------------------
-- sales_fact: one row per sold item, DELIVERED orders only.
-- Business rule: Cancelled and Returned orders do not count as revenue.
--   line_revenue = quantity x price x (1 - discount)
--   line_cost    = quantity x product cost
--   line_profit  = line_revenue - line_cost
-- Every analysis query reads from this view so the revenue definition
-- is written in exactly one place.
-- ---------------------------------------------------------------------
CREATE VIEW sales_fact AS
SELECT
    oi.order_item_id,
    o.order_id,
    o.order_date,
    SUBSTR(o.order_date, 1, 7)  AS order_month,
    SUBSTR(o.order_date, 1, 4)  AS order_year,
    o.customer_id,
    c.city,
    c.state,
    o.payment_method,
    p.product_id,
    p.product_name,
    p.category,
    oi.quantity,
    oi.unit_price,
    oi.discount_pct,
    ROUND(oi.quantity * oi.unit_price * (1 - oi.discount_pct / 100.0), 2)                          AS line_revenue,
    ROUND(oi.quantity * p.unit_cost, 2)                                                           AS line_cost,
    ROUND(oi.quantity * oi.unit_price * (1 - oi.discount_pct / 100.0) - oi.quantity * p.unit_cost, 2) AS line_profit
FROM order_items oi
JOIN orders    o ON o.order_id    = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products  p ON p.product_id  = oi.product_id
WHERE o.order_status = 'Delivered';
