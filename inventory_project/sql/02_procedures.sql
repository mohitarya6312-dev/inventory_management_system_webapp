-- ============================================================
-- STORED PROCEDURES
-- ============================================================

-- ── record_sale() ────────────────────────────────────────────
CREATE OR REPLACE PROCEDURE record_sale(
    p_product_id  INT,
    p_quantity    INT,
    p_sale_price  NUMERIC
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_current_stock  INT;
    v_product_name   VARCHAR;
BEGIN
    -- Lock row to prevent concurrent overselling
    SELECT stock_qty, name
      INTO v_current_stock, v_product_name
      FROM products
     WHERE product_id = p_product_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Product ID % not found', p_product_id
            USING ERRCODE = 'P0001';
    END IF;

    IF v_current_stock < p_quantity THEN
        RAISE EXCEPTION 'Insufficient stock for "%": available=%, requested=%',
            v_product_name, v_current_stock, p_quantity
            USING ERRCODE = 'P0002';
    END IF;

    INSERT INTO sales(product_id, quantity, sale_price)
    VALUES (p_product_id, p_quantity, p_sale_price);

    UPDATE products
       SET stock_qty = stock_qty - p_quantity
     WHERE product_id = p_product_id;

END;
$$;

-- ── receive_purchase() ───────────────────────────────────────
CREATE OR REPLACE PROCEDURE receive_purchase(
    p_product_id   INT,
    p_supplier_id  INT,
    p_quantity     INT,
    p_cost_price   NUMERIC
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_product_name VARCHAR;
BEGIN
    SELECT name INTO v_product_name
      FROM products
     WHERE product_id = p_product_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Product ID % does not exist', p_product_id
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO purchases(product_id, supplier_id, quantity, cost_price)
    VALUES (p_product_id, p_supplier_id, p_quantity, p_cost_price);

    UPDATE products
       SET stock_qty = stock_qty + p_quantity
     WHERE product_id = p_product_id;

END;
$$;

-- ── auto_reorder() ───────────────────────────────────────────
CREATE OR REPLACE PROCEDURE auto_reorder()
LANGUAGE plpgsql
AS $$
DECLARE
    v_rec    RECORD;
    v_needed INT;
    low_stock CURSOR FOR
        SELECT product_id, name, stock_qty, reorder_lvl
          FROM products
         WHERE stock_qty <= reorder_lvl
         ORDER BY product_id;
BEGIN
    OPEN low_stock;
    LOOP
        FETCH low_stock INTO v_rec;
        EXIT WHEN NOT FOUND;
        v_needed := (v_rec.reorder_lvl * 2) - v_rec.stock_qty;
        IF v_needed > 0 THEN
            RAISE NOTICE 'AUTO REORDER: Product % (%) — order % units.',
                v_rec.product_id, v_rec.name, v_needed;
        END IF;
    END LOOP;
    CLOSE low_stock;
END;
$$;
