-- ============================================================
-- TRIGGERS — Automatic Audit Logging
-- ============================================================

-- ── After sale trigger ───────────────────────────────────────
CREATE OR REPLACE FUNCTION trg_after_sale()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_old_stock INT;
    v_new_stock INT;
BEGIN
    SELECT stock_qty INTO v_new_stock
      FROM products WHERE product_id = NEW.product_id;

    v_old_stock := v_new_stock + NEW.quantity;

    INSERT INTO audit_log(product_id, action_type, qty_change, old_stock, new_stock)
    VALUES (NEW.product_id, 'SALE', -NEW.quantity, v_old_stock, v_new_stock);

    IF v_new_stock <= (SELECT reorder_lvl FROM products WHERE product_id = NEW.product_id) THEN
        RAISE WARNING 'REORDER ALERT: Product % stock=% is at/below reorder level.',
            NEW.product_id, v_new_stock;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER trg_log_sale
AFTER INSERT ON sales
FOR EACH ROW EXECUTE FUNCTION trg_after_sale();

-- ── After purchase trigger ───────────────────────────────────
CREATE OR REPLACE FUNCTION trg_after_purchase()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
DECLARE
    v_old_stock INT;
    v_new_stock INT;
BEGIN
    SELECT stock_qty INTO v_new_stock
      FROM products WHERE product_id = NEW.product_id;

    v_old_stock := v_new_stock - NEW.quantity;

    INSERT INTO audit_log(product_id, action_type, qty_change, old_stock, new_stock)
    VALUES (NEW.product_id, 'PURCHASE', NEW.quantity, v_old_stock, v_new_stock);

    RETURN NEW;
END;
$$;

CREATE OR REPLACE TRIGGER trg_log_purchase
AFTER INSERT ON purchases
FOR EACH ROW EXECUTE FUNCTION trg_after_purchase();
