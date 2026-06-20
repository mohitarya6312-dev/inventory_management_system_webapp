# src/db.py
# Database connection pool using psycopg2
# ─────────────────────────────────────────────────────────────

import os
import psycopg2
from psycopg2.pool import SimpleConnectionPool

# ── Config — edit these or use environment variables ──────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "dbname":   os.getenv("DB_NAME",     "inventorydb"),
    "user":     os.getenv("DB_USER",     "postgres"),
    "password": os.getenv("DB_PASSWORD", "password"),
}

# ── Connection pool (1–5 connections) ────────────────────────
_pool: SimpleConnectionPool | None = None


def init_pool():
    global _pool
    if _pool is None:
        _pool = SimpleConnectionPool(1, 5, **DB_CONFIG)


def get_conn() -> psycopg2.extensions.connection:
    init_pool()
    return _pool.getconn()


def release_conn(conn):
    if _pool and conn:
        _pool.putconn(conn)


def close_pool():
    global _pool
    if _pool:
        _pool.closeall()
        _pool = None


# ── Runtime configuration (used by the Streamlit web app) ─────
# These helpers let the web app's "Settings" page point the
# app at a different database without restarting the process.
# The CLI (main.py) never calls these, so its behaviour is
# unchanged — it just uses DB_CONFIG / env vars as before.

def configure(new_config: dict):
    """Replace DB_CONFIG and reset the connection pool so the
    next get_conn() call connects with the new credentials."""
    global DB_CONFIG
    DB_CONFIG = {**DB_CONFIG, **new_config}
    close_pool()


def get_current_config() -> dict:
    return dict(DB_CONFIG)


def test_connection(config: dict | None = None) -> tuple[bool, str]:
    """Try a one-off connection (outside the pool) with the given
    config (or the current DB_CONFIG). Returns (ok, message)."""
    cfg = {**DB_CONFIG, **(config or {})}
    try:
        conn = psycopg2.connect(connect_timeout=5, **cfg)
        conn.close()
        return True, f"Connected to '{cfg['dbname']}' on {cfg['host']}:{cfg['port']} as {cfg['user']}."
    except Exception as e:
        return False, str(e)
