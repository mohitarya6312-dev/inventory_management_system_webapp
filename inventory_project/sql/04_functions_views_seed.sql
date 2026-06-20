-- ============================================================
-- FUNCTIONS & VIEWS
-- ============================================================

-- ── total_inventory_value() ──────────────────────────────────
CREATE OR REPLACE FUNCTION total_inventory_value()
RETURNS NUMERIC LANGUAGE plpgsql AS $$
DECLARE v_total NUMERIC := 0;
BEGIN
    SELECT COALESCE(SUM(stock_qty * unit_price), 0) INTO v_total FROM products;
    RETURN v_total;
END;
$$;

-- ── low_stock_products() ─────────────────────────────────────
CREATE OR REPLACE FUNCTION low_stock_products()
RETURNS TABLE(product_id INT, name VARCHAR, stock_qty INT,
              reorder_lvl INT, deficit INT)
LANGUAGE plpgsql AS $$
BEGIN
    RETURN QUERY
    SELECT p.product_id, p.name, p.stock_qty, p.reorder_lvl,
           (p.reorder_lvl - p.stock_qty) AS deficit
    FROM   products p
    WHERE  p.stock_qty <= p.reorder_lvl
    ORDER  BY deficit DESC;
END;
$$;

-- ── vw_inventory_dashboard ───────────────────────────────────
CREATE OR REPLACE VIEW vw_inventory_dashboard AS
SELECT
    p.product_id,
    p.name,
    p.category,
    p.stock_qty,
    p.unit_price,
    (p.stock_qty * p.unit_price)      AS stock_value,
    COALESCE(s.total_sold, 0)          AS units_sold_30d,
    CASE WHEN p.stock_qty <= p.reorder_lvl THEN 'REORDER' ELSE 'OK' END AS stock_status
FROM products p
LEFT JOIN (
    SELECT product_id, SUM(quantity) AS total_sold
    FROM   sales
    WHERE  sold_at >= NOW() - INTERVAL '30 days'
    GROUP  BY product_id
) s ON s.product_id = p.product_id
ORDER BY p.name;

-- ── seed data ────────────────────────────────────────────────
INSERT INTO suppliers(company_name, contact_email, phone) VALUES
    ('TechSource Pvt Ltd',   'orders@techsource.in',  '+91-9800000001'),
    ('GlobalElec Imports',   'supply@globalelec.com', '+91-9800000002'),
    ('FastParts Wholesale',  'bulk@fastparts.in',     '+91-9800000003');

INSERT INTO products(name, category, unit_price, reorder_lvl) VALUES
    ('Laptop 14 Pro',       'Laptops',      54999.00, 5),
    ('Wireless Mouse',      'Peripherals',    899.00, 20),
    ('USB-C Hub 7-Port',    'Accessories',   1499.00, 15),
    ('Mechanical Keyboard', 'Peripherals',   3299.00, 10),
    ('27" 4K Monitor',      'Displays',     28999.00, 3),
    ('256GB SSD',           'Storage',       4599.00, 25),
    ('Webcam HD 1080p',     'Peripherals',   2199.00, 12),
    ('Laptop Stand',        'Accessories',    799.00, 30);
