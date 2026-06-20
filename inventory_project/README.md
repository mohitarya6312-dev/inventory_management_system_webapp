# TechMart — Inventory Management System
**ADBMS Day 05 | Python + PostgreSQL + Streamlit | Mohit Kumar | 23BAI70230**

---

## What This Project Does
- Manages product inventory with **PostgreSQL Stored Procedures**
- Every stock change is automatically logged via **Triggers** → `audit_log`
- Two front-ends over the same database:
  - **Web app** (`app.py`) — Streamlit dashboard, forms, and tables, run in a browser
  - **CLI** (`main.py`) — the original terminal menu, unchanged

---

## Project Structure
```
inventory_project/
├── app.py                      ← NEW: Streamlit web app — run this
├── main.py                     ← Original CLI — still works, unchanged
├── setup_db.py                 ← Run once from a terminal to set up the database
│                                  (or use the "Settings" page inside the web app)
├── requirements.txt
├── .streamlit/
│   └── config.toml             ← Web app theme
├── src/
│   ├── db.py                   ← Connection pool (psycopg2) + runtime config helpers
│   ├── inventory.py             } original CLI business logic — unchanged
│   ├── reports.py               }
│   ├── web_inventory.py        ← NEW: same logic, returns/raises instead of print()
│   ├── web_reports.py          ← NEW: same queries, returns pandas DataFrames
│   └── web_setup.py            ← NEW: create DB / run SQL files from the web app
└── sql/
    ├── 01_schema.sql              ← Tables
    ├── 02_procedures.sql          ← record_sale(), receive_purchase()
    ├── 03_triggers.sql            ← Audit log triggers
    └── 04_functions_views_seed.sql← Functions, view, seed data
```

The web app doesn't touch the SQL or the original `src/inventory.py` / `src/reports.py` —
it calls the same stored procedures and runs the same queries through a small new
service layer (`web_inventory.py`, `web_reports.py`) built for returning data to a UI
instead of printing it to a terminal.

---

## Quick Start — Web App

### 1. Install Python packages
```bash
pip install -r requirements.txt
```

### 2. Make sure PostgreSQL is running
Any reachable PostgreSQL server works — local, Docker, or a managed Postgres
(Supabase, Neon, RDS, etc.).

### 3. Launch the app
```bash
streamlit run app.py
```
This opens `http://localhost:8501` in your browser.

### 4. First-time database setup — from the browser
Open **⚙️ Settings** in the sidebar:
1. Enter your host / port / database name / user / password and click **Save & Connect**.
2. Click **Create database if missing** (creates the database itself if it doesn't exist yet).
3. Click **Initialize schema** — this runs the same 4 SQL files as `setup_db.py`
   (tables, stored procedures, triggers, functions, view, and seed data: 8 products + 3 suppliers).

You only need to do this once. After that, just `streamlit run app.py` and log straight in.

> Default credentials (matching the original CLI defaults) are pre-filled:
> `localhost:5432`, db `inventorydb`, user `postgres`, password `password`.

### Configuring credentials without typing them in every time
Set environment variables before launching, same as the CLI:
```bash
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=inventorydb
export DB_USER=postgres
export DB_PASSWORD=yourpassword
streamlit run app.py
```
Or, for a deployed app, create `.streamlit/secrets.toml`:
```toml
DB_HOST = "your-host"
DB_PORT = 5432
DB_NAME = "inventorydb"
DB_USER = "your-user"
DB_PASSWORD = "your-password"
```

---

## Web App Pages
| Page | What it does |
|---|---|
| 📊 Dashboard | Total inventory value, product count, reorder count + full dashboard view |
| 📦 Stock Levels | All products, searchable, with reorder status highlighted |
| ⚠️ Low Stock Alerts | Products at/below reorder level, via `low_stock_products()` |
| 🚚 Suppliers | Supplier directory |
| ➕ Add Product | Form to insert a new product |
| 🧾 Record Sale | Calls `record_sale()` — validates stock, logs to `audit_log` via trigger |
| 📥 Receive Purchase | Calls `receive_purchase()` — restocks, logs to `audit_log` via trigger |
| 🛒 Bulk Sale | Editable table of line items — **all-or-nothing** transaction or **savepoints** (skip failed lines, commit the rest) |
| 🗂️ Audit Trail | Full or per-product audit log |
| ⚙️ Settings | Connect to a database, create it, and run the setup SQL — all from the browser |

---

## Alternative: Run the Original CLI
The terminal version still works exactly as before, with no changes:
```bash
export DB_HOST=localhost DB_PORT=5432 DB_NAME=inventorydb DB_USER=postgres DB_PASSWORD=yourpassword
python setup_db.py   # once
python main.py
```

| Option | Feature |
|--------|---------|
| 1 | View all stock levels |
| 2 | Low stock alert |
| 3 | Inventory dashboard (view + function) |
| 4 | View suppliers |
| 5 | Add new product |
| 6 | Record sale (calls `record_sale()` procedure) |
| 7 | Receive purchase (calls `receive_purchase()` procedure) |
| 8 | Bulk sale — all-or-nothing transaction |
| 9 | Bulk sale — with savepoints (partial rollback) |
| 10 | Full audit trail |
| 11 | Audit trail for one product |

---

## Key Concepts Used
- **Stored Procedures** — `record_sale()`, `receive_purchase()`, `auto_reorder()`
- **Triggers** — `trg_log_sale`, `trg_log_purchase` auto-write to `audit_log`
- **Functions** — `total_inventory_value()`, `low_stock_products()`
- **Views** — `vw_inventory_dashboard`
- **Transactions** — `conn.autocommit = False` + `commit()` / `rollback()`
- **Savepoints** — Partial rollback inside bulk operations
- **Connection Pool** — `psycopg2.pool.SimpleConnectionPool`

---

## Notes & Limitations
- The connection pool / current DB config in `src/db.py` is process-wide. If you deploy
  the web app for multiple simultaneous users, everyone shares one database connection —
  changing the connection in **Settings** affects all open sessions. That's fine for a
  single-team/internal tool; it isn't built for multi-tenant hosting of different databases.
- **Known issue in the original SQL** (present before this conversion, not introduced by
  it): in `sql/03_triggers.sql`, `trg_after_sale` and `trg_after_purchase` read
  `products.stock_qty` *after* the row is inserted into `sales`/`purchases` but *before*
  the stored procedure's own `UPDATE products SET stock_qty = ...` runs. That means the
  `old_stock` / `new_stock` values written to `audit_log` are off — they're computed from
  the pre-transaction stock rather than the actual before/after values. Live stock levels
  (`products.stock_qty`) are correct either way; only the historical numbers shown in the
  **Audit Trail** are affected. Happy to fix this (swap the `UPDATE` to run before the
  `INSERT`, or recompute it differently in the trigger) if you'd like — just ask.
