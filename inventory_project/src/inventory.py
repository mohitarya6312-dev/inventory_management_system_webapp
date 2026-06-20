# src/inventory.py
# Business logic — wraps PostgreSQL stored procedures
# ─────────────────────────────────────────────────────────────

import psycopg2
from src.db import get_conn, release_conn


# ── Add product ───────────────────────────────────────────────
def add_product(name: str, category: str, price: float,
                reorder_lvl: int = 10) -> int:
    """Insert a new product and return its generated product_id."""
    conn = get_conn()
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO products(name, category, unit_price, reorder_lvl)
                   VALUES (%s, %s, %s, %s) RETURNING product_id""",
                (name, category, price, reorder_lvl),
            )
            product_id = cur.fetchone()[0]
            conn.commit()
            print(f"  [ADD] '{name}' created — product_id={product_id}")
            return product_id
    except Exception as e:
        conn.rollback()
        print(f"  [ERROR] add_product: {e}")
        raise
    finally:
        release_conn(conn)


# ── Sell product (calls record_sale stored procedure) ─────────
def sell_product(product_id: int, quantity: int, price: float):
    """
    Calls the record_sale() stored procedure.
    The procedure validates stock, decrements atomically.
    The trigger trg_log_sale writes audit_log automatically.
    """
    conn = get_conn()
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(
                "CALL record_sale(%s, %s, %s)",
                (product_id, quantity, price),
            )
            conn.commit()
            print(f"  [SALE] Product {product_id}: -{quantity} units @ ₹{price:.2f}")
    except psycopg2.DatabaseError as e:
        conn.rollback()
        code = e.pgcode
        if code == "P0001":
            print(f"  [ERROR] Product not found: {e.pgerror.strip()}")
        elif code == "P0002":
            print(f"  [ERROR] Insufficient stock: {e.pgerror.strip()}")
        else:
            print(f"  [DB ERROR {code}] {e.pgerror.strip()}")
        raise
    finally:
        release_conn(conn)


# ── Receive stock (calls receive_purchase stored procedure) ───
def receive_stock(product_id: int, supplier_id: int,
                  quantity: int, cost: float):
    """
    Calls receive_purchase() stored procedure.
    Trigger trg_log_purchase writes audit_log automatically.
    """
    conn = get_conn()
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(
                "CALL receive_purchase(%s, %s, %s, %s)",
                (product_id, supplier_id, quantity, cost),
            )
            conn.commit()
            print(f"  [PURCHASE] Product {product_id}: +{quantity} units received.")
    except psycopg2.DatabaseError as e:
        conn.rollback()
        print(f"  [DB ERROR {e.pgcode}] {e.pgerror.strip()}")
        raise
    finally:
        release_conn(conn)


# ── Bulk sale — all-or-nothing ────────────────────────────────
def bulk_sale(items: list[tuple]):
    """
    Process a list of (product_id, quantity, price) as ONE transaction.
    If ANY item fails, the ENTIRE batch is rolled back.
    """
    conn = get_conn()
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            for pid, qty, price in items:
                cur.execute("CALL record_sale(%s, %s, %s)", (pid, qty, price))
            conn.commit()
            print(f"  [BULK SALE] {len(items)} items committed.")
    except psycopg2.DatabaseError as e:
        conn.rollback()
        print(f"  [BULK ROLLBACK] All {len(items)} items rolled back.")
        print(f"  Reason: {e.pgerror.strip()}")
        raise
    finally:
        release_conn(conn)


# ── Bulk sale with savepoints ─────────────────────────────────
def bulk_sale_with_savepoints(items: list[tuple]):
    """
    Process batch sales using savepoints.
    Failed items are skipped; successful items are committed.
    """
    conn = get_conn()
    failed, success = [], []
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            for i, (pid, qty, price) in enumerate(items):
                sp = f"sp_{i}"
                cur.execute(f"SAVEPOINT {sp}")
                try:
                    cur.execute("CALL record_sale(%s, %s, %s)", (pid, qty, price))
                    success.append(pid)
                    print(f"  [OK]   Product {pid}: -{qty} units")
                except psycopg2.DatabaseError as e:
                    cur.execute(f"ROLLBACK TO SAVEPOINT {sp}")
                    failed.append((pid, e.pgerror.strip()))
                    print(f"  [SKIP] Product {pid}: {e.pgerror.strip()}")
            conn.commit()
        print(f"\n  Committed: {len(success)} | Skipped: {len(failed)}")
        if failed:
            for pid, msg in failed:
                print(f"    ✗ Product {pid}: {msg}")
    except Exception as e:
        conn.rollback()
        print(f"  [CRITICAL] Full rollback: {e}")
    finally:
        release_conn(conn)
