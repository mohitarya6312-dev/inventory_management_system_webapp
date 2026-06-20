# src/reports.py
# Read-only reporting queries
# ─────────────────────────────────────────────────────────────

from src.db import get_conn, release_conn


def show_stock_levels():
    """Display all products with current stock and reorder status."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT product_id, name, category, stock_qty, reorder_lvl,
                       unit_price,
                       CASE WHEN stock_qty <= reorder_lvl THEN '⚠ REORDER' ELSE '✓ OK' END
                FROM   products
                ORDER  BY name
            """)
            rows = cur.fetchall()
        _divider(80)
        print(f"  {'ID':>4}  {'Product':<22} {'Category':<14} {'Stock':>6} {'Reorder':>8} {'Price':>10}  Status")
        _divider(80)
        for r in rows:
            print(f"  {r[0]:>4}  {r[1]:<22} {str(r[2]):<14} {r[3]:>6} {r[4]:>8} {float(r[5]):>10,.2f}  {r[6]}")
        _divider(80)
        print(f"  {len(rows)} products total.\n")
    finally:
        release_conn(conn)


def low_stock_alert():
    """List products at or below reorder level."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT product_id, name, stock_qty, reorder_lvl
                FROM   products
                WHERE  stock_qty <= reorder_lvl
                ORDER  BY stock_qty
            """)
            rows = cur.fetchall()
        if rows:
            print(f"\n  ⚠  {len(rows)} product(s) need reordering:\n")
            for r in rows:
                deficit = r[3] - r[2]
                print(f"  Product {r[0]:>3} | {r[1]:<22} | stock={r[2]:>4} | reorder_lvl={r[3]:>4} | need {deficit} more")
        else:
            print("  ✓  All products above reorder level.")
        print()
    finally:
        release_conn(conn)


def show_audit_trail(product_id: int = None):
    """Display audit log, optionally filtered by product."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT l.log_id, p.name, l.action_type,
                       l.qty_change, l.old_stock, l.new_stock, l.logged_at
                FROM   audit_log l
                JOIN   products  p ON p.product_id = l.product_id
            """
            params = ()
            if product_id:
                sql += " WHERE l.product_id = %s"
                params = (product_id,)
            sql += " ORDER BY l.logged_at"
            cur.execute(sql, params)
            rows = cur.fetchall()

        _divider(80)
        print(f"  {'#':>4}  {'Product':<22} {'Action':<10} {'Chg':>6} {'Old':>6} {'New':>6}  Timestamp")
        _divider(80)
        for r in rows:
            chg = f"{r[3]:+d}"
            print(f"  {r[0]:>4}  {r[1]:<22} {r[2]:<10} {chg:>6} {r[4]:>6} {r[5]:>6}  {r[6].strftime('%Y-%m-%d %H:%M:%S')}")
        _divider(80)
        print(f"  {len(rows)} audit entries.\n")
    finally:
        release_conn(conn)


def show_dashboard():
    """Full inventory dashboard using the view and functions."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT total_inventory_value()")
            total_val = float(cur.fetchone()[0])

            cur.execute("SELECT * FROM vw_inventory_dashboard")
            rows = cur.fetchall()

        _divider(90)
        print(f"  INVENTORY DASHBOARD          Total Value: ₹{total_val:>12,.2f}")
        _divider(90)
        print(f"  {'ID':>4}  {'Product':<22} {'Category':<14} {'Stock':>6} {'Value':>12} {'Sold30d':>8}  Status")
        _divider(90)
        for r in rows:
            flag = " ⚠" if r[7] == "REORDER" else ""
            print(f"  {r[0]:>4}  {r[1]:<22} {str(r[2]):<14} {r[3]:>6} {float(r[5]):>12,.2f} {r[6]:>8}  {r[7]}{flag}")
        _divider(90)
        print()
    finally:
        release_conn(conn)


def show_suppliers():
    """List all suppliers."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT supplier_id, company_name, contact_email, phone FROM suppliers ORDER BY supplier_id")
            rows = cur.fetchall()
        _divider(70)
        print(f"  {'ID':>4}  {'Company':<25} {'Email':<28} Phone")
        _divider(70)
        for r in rows:
            print(f"  {r[0]:>4}  {r[1]:<25} {str(r[2]):<28} {r[3]}")
        _divider(70)
        print(f"  {len(rows)} suppliers.\n")
    finally:
        release_conn(conn)


def _divider(n=70):
    print("  " + "─" * n)
