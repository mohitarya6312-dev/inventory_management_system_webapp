# src/web_setup.py
# Database provisioning helpers used by the Streamlit "Settings" page.
# Lets the web app create the database and run the SQL files
# (sql/01..04) from the browser, instead of requiring the user
# to run `python setup_db.py` from a terminal first.
# ─────────────────────────────────────────────────────────────

from pathlib import Path
import psycopg2
from psycopg2 import sql

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
SQL_FILES = [
    "01_schema.sql",
    "02_procedures.sql",
    "03_triggers.sql",
    "04_functions_views_seed.sql",
]


def create_database_if_missing(config: dict) -> str:
    """Connect to the 'postgres' maintenance DB and create the
    target database if it doesn't already exist."""
    maint_config = {**config, "dbname": "postgres"}
    conn = psycopg2.connect(connect_timeout=5, **maint_config)
    conn.autocommit = True
    try:
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (config["dbname"],))
        exists = cur.fetchone() is not None
        if exists:
            return f"Database '{config['dbname']}' already exists — nothing to do."
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(config["dbname"])))
        return f"Database '{config['dbname']}' created."
    finally:
        conn.close()


def schema_exists(config: dict) -> bool:
    """Check whether the 'products' table already exists in the target DB."""
    conn = psycopg2.connect(connect_timeout=5, **config)
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = 'products'
        """)
        return cur.fetchone() is not None
    finally:
        conn.close()


def initialize_schema(config: dict) -> list[str]:
    """
    Run all SQL files (schema, procedures, triggers, functions/views/seed)
    in order. NOTE: 01_schema.sql DROPs and recreates all tables — this
    erases any existing data, by design (mirrors setup_db.py).
    """
    log = []
    conn = psycopg2.connect(connect_timeout=5, **config)
    conn.autocommit = True
    try:
        cur = conn.cursor()
        for fname in SQL_FILES:
            path = SQL_DIR / fname
            sql_text = path.read_text()
            cur.execute(sql_text)
            log.append(f"✓ {fname} executed")
        cur.close()
    finally:
        conn.close()
    return log
