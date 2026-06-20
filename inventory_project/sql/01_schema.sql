-- ============================================================
-- INVENTORY MANAGEMENT SYSTEM — Schema
-- ADBMS Day 05 | Mohit Kumar | 23BAI70230
-- ============================================================

-- Drop existing objects (safe re-run)
DROP TABLE IF EXISTS audit_log  CASCADE;
DROP TABLE IF EXISTS sales      CASCADE;
DROP TABLE IF EXISTS purchases  CASCADE;
DROP TABLE IF EXISTS products   CASCADE;
DROP TABLE IF EXISTS suppliers  CASCADE;

-- ── products ────────────────────────────────────────────────
CREATE TABLE products (
    product_id   SERIAL        PRIMARY KEY,
    name         VARCHAR(150)  NOT NULL,
    category     VARCHAR(80),
    unit_price   NUMERIC(10,2) NOT NULL CHECK (unit_price > 0),
    stock_qty    INT           NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    reorder_lvl  INT           NOT NULL DEFAULT 10,
    created_at   TIMESTAMP     DEFAULT NOW()
);

-- ── suppliers ───────────────────────────────────────────────
CREATE TABLE suppliers (
    supplier_id   SERIAL        PRIMARY KEY,
    company_name  VARCHAR(150)  NOT NULL,
    contact_email VARCHAR(120)  UNIQUE,
    phone         VARCHAR(20)
);

-- ── sales ───────────────────────────────────────────────────
CREATE TABLE sales (
    sale_id     SERIAL        PRIMARY KEY,
    product_id  INT           NOT NULL REFERENCES products(product_id),
    quantity    INT           NOT NULL CHECK (quantity > 0),
    sale_price  NUMERIC(10,2) NOT NULL,
    sold_at     TIMESTAMP     DEFAULT NOW()
);

-- ── purchases ───────────────────────────────────────────────
CREATE TABLE purchases (
    purchase_id  SERIAL        PRIMARY KEY,
    product_id   INT           NOT NULL REFERENCES products(product_id),
    supplier_id  INT           REFERENCES suppliers(supplier_id),
    quantity     INT           NOT NULL CHECK (quantity > 0),
    cost_price   NUMERIC(10,2) NOT NULL,
    received_at  TIMESTAMP     DEFAULT NOW()
);

-- ── audit_log (written by triggers only) ────────────────────
CREATE TABLE audit_log (
    log_id      SERIAL       PRIMARY KEY,
    product_id  INT          NOT NULL,
    action_type VARCHAR(20)  NOT NULL,   -- 'SALE' | 'PURCHASE' | 'ADJUSTMENT'
    qty_change  INT          NOT NULL,   -- negative for sales, positive for purchases
    old_stock   INT,
    new_stock   INT,
    logged_at   TIMESTAMP    DEFAULT NOW()
);
