#!/usr/bin/env python3
# setup_db.py
# Run this ONCE to create tables, procedures, triggers, functions, and seed data.
# Usage: python setup_db.py
# ─────────────────────────────────────────────────────────────

import os
import psycopg2

DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "dbname":   os.getenv("DB_NAME",     "inventorydb"),
    "user":     os.getenv("DB_USER",     "postgres"),
    "password": os.getenv("DB_PASSWORD", "password"),
}

SQL_FILES = [
    "sql/01_schema.sql",
    "sql/02_procedures.sql",
    "sql/03_triggers.sql",
    "sql/04_functions_views_seed.sql",
]

def run():
    print("── Connecting to PostgreSQL ──────────────────────────")
    print(f"   host={DB_CONFIG['host']}  db={DB_CONFIG['dbname']}  user={DB_CONFIG['user']}")

    try:
        conn = psycopg2.connect(**DB_CONFIG)
    except psycopg2.OperationalError as e:
        print(f"\n[ERROR] Cannot connect: {e}")
        print("\nTip: Edit DB_CONFIG in setup_db.py  OR  set environment variables:")
        print("  DB_HOST  DB_PORT  DB_NAME  DB_USER  DB_PASSWORD")
        return

    conn.autocommit = True
    cur = conn.cursor()

    for path in SQL_FILES:
        print(f"\n── Running {path} ──")
        with open(path, "r") as f:
            sql = f.read()
        try:
            cur.execute(sql)
            print(f"   ✓ Done")
        except psycopg2.Error as e:
            print(f"   ✗ Error: {e}")
            conn.close()
            return

    cur.close()
    conn.close()
    print("\n── Setup complete! ───────────────────────────────────")
    print("   Run:  python main.py")

if __name__ == "__main__":
    run()
