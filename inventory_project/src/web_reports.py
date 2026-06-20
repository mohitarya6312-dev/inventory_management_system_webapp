# src/web_reports.py
# Web-facing read-only reporting layer for the Streamlit app.
#
# Mirrors src/reports.py (used by the original CLI) but returns
# pandas DataFrames / plain values instead of printing tables.
# The CLI (main.py, src/reports.py) is untouched.
# ─────────────────────────────────────────────────────────────

import pandas as pd
from src.db import get_conn, release_conn


def _query(sql: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
        return pd.DataFrame(rows, columns=cols)
    finally:
        release_conn(conn)


def get_stock_levels() -> pd.DataFrame:
    """All products with current stock and reorder status."""
    return _query("""
        SELECT product_id AS "ID", name AS "Product", category AS "Category",
               stock_qty AS "Stock", reorder_lvl AS "Reorder Lvl",
               unit_price AS "Unit Price (₹)",
               CASE WHEN stock_qty <= reorder_lvl THEN '⚠ REORDER' ELSE '✓ OK' END AS "Status"
        FROM   products
        ORDER  BY name
    """)


def get_low_stock() -> pd.DataFrame:
    """Products at or below reorder level, using the low_stock_products() function."""
    return _query("""
        SELECT product_id AS "ID", name AS "Product", stock_qty AS "Stock",
               reorder_lvl AS "Reorder Lvl", deficit AS "Units Needed"
        FROM   low_stock_products()
        ORDER  BY deficit DESC
    """)


def get_dashboard() -> tuple[float, pd.DataFrame]:
    """Total inventory value (via function) + the dashboard view."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT total_inventory_value()")
            total_val = float(cur.fetchone()[0])
    finally:
        release_conn(conn)

    df = _query("""
        SELECT product_id AS "ID", name AS "Product", category AS "Category",
               stock_qty AS "Stock", unit_price AS "Unit Price (₹)",
               stock_value AS "Stock Value (₹)", units_sold_30d AS "Sold (30d)",
               stock_status AS "Status"
        FROM   vw_inventory_dashboard
    """)
    return total_val, df


def get_suppliers() -> pd.DataFrame:
    """All suppliers."""
    return _query("""
        SELECT supplier_id AS "ID", company_name AS "Company",
               contact_email AS "Email", phone AS "Phone"
        FROM   suppliers
        ORDER  BY supplier_id
    """)


def get_audit_trail(product_id: int | None = None) -> pd.DataFrame:
    """Audit log, optionally filtered by product."""
    sql = """
        SELECT l.log_id AS "#", p.name AS "Product", l.action_type AS "Action",
               l.qty_change AS "Qty Change", l.old_stock AS "Old Stock",
               l.new_stock AS "New Stock", l.logged_at AS "Timestamp"
        FROM   audit_log l
        JOIN   products  p ON p.product_id = l.product_id
    """
    params: tuple = ()
    if product_id:
        sql += " WHERE l.product_id = %s"
        params = (product_id,)
    sql += " ORDER BY l.logged_at DESC"
    return _query(sql, params)


def get_products_lookup() -> pd.DataFrame:
    """Lightweight product list for dropdowns (id, name, stock, price)."""
    return _query("""
        SELECT product_id AS "ID", name AS "Name", stock_qty AS "Stock",
               unit_price AS "Unit Price (₹)"
        FROM   products
        ORDER  BY name
    """)
