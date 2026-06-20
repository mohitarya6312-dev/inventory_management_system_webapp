# src/web_inventory.py
# Web-facing business logic layer for the Streamlit app.
#
# This mirrors src/inventory.py (used by the original CLI) but
# returns values / raises exceptions instead of printing to the
# console, so the Streamlit UI can show results with st.success /
# st.error. The CLI (main.py, src/inventory.py) is untouched.
# ─────────────────────────────────────────────────────────────

import psycopg2
from src.db import get_conn, release_conn


class InventoryError(Exception):
    """Raised for any business-rule or database error that the
    UI should show to the user as a friendly message."""
    pass


def _db_message(e: psycopg2.DatabaseError) -> str:
    msg = (e.pgerror or str(e)).strip()
    # Strip the verbose "ERROR:  " / "CONTEXT:" PL/pgSQL noise for
    # a cleaner message in the UI, keep the first line only.
    first_line = msg.splitlines()[0]
    return first_line.replace("ERROR:", "").strip()


# ── Add product ───────────────────────────────────────────────
def add_product(name: str, category: str, price: float, reorder_lvl: int = 10) -> int:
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
        return product_id
    except psycopg2.DatabaseError as e:
        conn.rollback()
        raise InventoryError(_db_message(e)) from e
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
            cur.execute("CALL record_sale(%s, %s, %s)", (product_id, quantity, price))
        conn.commit()
    except psycopg2.DatabaseError as e:
        conn.rollback()
        raise InventoryError(_db_message(e)) from e
    finally:
        release_conn(conn)


# ── Receive stock (calls receive_purchase stored procedure) ───
def receive_stock(product_id: int, supplier_id: int, quantity: int, cost: float):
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
    except psycopg2.DatabaseError as e:
        conn.rollback()
        raise InventoryError(_db_message(e)) from e
    finally:
        release_conn(conn)


# ── Bulk sale — all-or-nothing ────────────────────────────────
def bulk_sale(items: list[tuple]):
    """
    Process a list of (product_id, quantity, price) as ONE transaction.
    If ANY item fails, the ENTIRE batch is rolled back.
    Returns the number of items committed, or raises InventoryError.
    """
    conn = get_conn()
    try:
        conn.autocommit = False
        with conn.cursor() as cur:
            for pid, qty, price in items:
                cur.execute("CALL record_sale(%s, %s, %s)", (pid, qty, price))
        conn.commit()
        return len(items)
    except psycopg2.DatabaseError as e:
        conn.rollback()
        raise InventoryError(_db_message(e)) from e
    finally:
        release_conn(conn)


# ── Bulk sale with savepoints ─────────────────────────────────
def bulk_sale_with_savepoints(items: list[tuple]):
    """
    Process batch sales using savepoints.
    Failed items are skipped; successful items are committed.
    Returns (success: list[int], failed: list[tuple[int, str]]).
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
                except psycopg2.DatabaseError as e:
                    cur.execute(f"ROLLBACK TO SAVEPOINT {sp}")
                    failed.append((pid, _db_message(e)))
        conn.commit()
        return success, failed
    except Exception as e:
        conn.rollback()
        raise InventoryError(str(e)) from e
    finally:
        release_conn(conn)
