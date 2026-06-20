# app.py
# TechMart — Inventory Management System (Web App)
# Streamlit front-end over the existing PostgreSQL schema
# (stored procedures, triggers, functions, views).
# Original CLI (main.py) is untouched and still works.
# ─────────────────────────────────────────────────────────────

import pandas as pd
import psycopg2
import streamlit as st

from src import db
from src import web_reports as reports
from src import web_setup as setup
from src.web_inventory import (
    InventoryError,
    add_product,
    bulk_sale,
    bulk_sale_with_savepoints,
    receive_stock,
    sell_product,
)

st.set_page_config(
    page_title="TechMart Inventory",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Minimal custom styling on top of the theme ─────────────────
st.markdown(
    """
    <style>
      div[data-testid="stMetric"] {
          background: #F1F5F4;
          border: 1px solid #E2E8E7;
          border-radius: 10px;
          padding: 14px 16px 10px 16px;
      }
      div[data-testid="stMetricLabel"] { font-weight: 600; }
      .sidebar-brand {
          font-size: 1.15rem;
          font-weight: 700;
          color: #0F766E;
          line-height: 1.3;
          margin-bottom: 0px;
      }
      .sidebar-sub {
          font-size: 0.78rem;
          color: #6B7280;
          margin-bottom: 14px;
      }
      .status-pill {
          display: inline-block;
          padding: 3px 10px;
          border-radius: 999px;
          font-size: 0.80rem;
          font-weight: 600;
      }
      .status-ok   { background: #DCFCE7; color: #166534; }
      .status-bad  { background: #FEE2E2; color: #991B1B; }
    </style>
    """,
    unsafe_allow_html=True,
)

PAGES = [
    "📊 Dashboard",
    "📦 Stock Levels",
    "⚠️ Low Stock Alerts",
    "🚚 Suppliers",
    "➕ Add Product",
    "🧾 Record Sale",
    "📥 Receive Purchase",
    "🛒 Bulk Sale",
    "🗂️ Audit Trail",
    "⚙️ Settings",
]


# ── Optional: pick up DB config from st.secrets (e.g. for Streamlit
# Community Cloud deployments with a managed Postgres add-on) ──
if "secrets_applied" not in st.session_state:
    try:
        if "DB_HOST" in st.secrets:
            cur = db.get_current_config()
            db.configure({
                "host": st.secrets.get("DB_HOST", cur["host"]),
                "port": int(st.secrets.get("DB_PORT", cur["port"])),
                "dbname": st.secrets.get("DB_NAME", cur["dbname"]),
                "user": st.secrets.get("DB_USER", cur["user"]),
                "password": st.secrets.get("DB_PASSWORD", cur["password"]),
            })
    except Exception:
        pass
    st.session_state.secrets_applied = True


# ── Connection status (checked lazily, cached in session) ─────
def refresh_connection_status():
    ok, msg = db.test_connection()
    st.session_state.conn_ok = ok
    st.session_state.conn_msg = msg


if "conn_ok" not in st.session_state:
    refresh_connection_status()


def require_connection() -> bool:
    """Show a friendly message + stop the page if the DB isn't reachable."""
    if not st.session_state.conn_ok:
        st.error(
            "Can't reach the database. Go to **⚙️ Settings** to configure the "
            "connection and (if needed) initialize the schema."
        )
        st.caption(st.session_state.conn_msg)
        return False
    return True


# ── Sidebar ─────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="sidebar-brand">📦 TechMart</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sidebar-sub">Inventory Management System</div>',
        unsafe_allow_html=True,
    )

    if st.session_state.conn_ok:
        st.markdown(
            '<span class="status-pill status-ok">● Connected</span>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<span class="status-pill status-bad">● Not connected</span>',
            unsafe_allow_html=True,
        )

    st.write("")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption("ADBMS Day 05 · Python + PostgreSQL")
    st.caption("Mohit Kumar · 23BAI70230")


# ── Helpers ──────────────────────────────────────────────────────
def style_status(df: pd.DataFrame, status_col: str = "Status"):
    """Tint rows red when the Status column flags REORDER."""
    def _row(row):
        is_reorder = "REORDER" in str(row.get(status_col, ""))
        color = "background-color: #FEF2F2" if is_reorder else ""
        return [color] * len(row)
    return df.style.apply(_row, axis=1)


def product_options(lookup: pd.DataFrame) -> dict:
    return {
        f"{int(r.ID)} — {r.Name}  (stock: {int(r.Stock)})": int(r.ID)
        for r in lookup.itertuples()
    }


# ── Pages ────────────────────────────────────────────────────────
def page_dashboard():
    st.title("📊 Inventory Dashboard")
    if not require_connection():
        return
    try:
        total_val, df = reports.get_dashboard()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    reorder_count = int((df["Status"] == "REORDER").sum()) if not df.empty else 0
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Inventory Value", f"₹{total_val:,.2f}")
    c2.metric("Products Tracked", len(df))
    c3.metric("Need Reorder", reorder_count)

    st.write("")
    if df.empty:
        st.info("No products yet. Add one from **➕ Add Product**.")
    else:
        st.dataframe(style_status(df), width='stretch', hide_index=True)


def page_stock_levels():
    st.title("📦 Stock Levels")
    if not require_connection():
        return
    try:
        df = reports.get_stock_levels()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    search = st.text_input("Search by product or category", "")
    if search:
        mask = (
            df["Product"].str.contains(search, case=False, na=False)
            | df["Category"].str.contains(search, case=False, na=False)
        )
        df = df[mask]

    st.dataframe(style_status(df), width='stretch', hide_index=True)
    st.caption(f"{len(df)} product(s).")


def page_low_stock():
    st.title("⚠️ Low Stock Alerts")
    if not require_connection():
        return
    try:
        df = reports.get_low_stock()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    if df.empty:
        st.success("All products are above their reorder level. ✓")
    else:
        st.warning(f"{len(df)} product(s) need reordering.")
        st.dataframe(df, width='stretch', hide_index=True)


def page_suppliers():
    st.title("🚚 Suppliers")
    if not require_connection():
        return
    try:
        df = reports.get_suppliers()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return
    st.dataframe(df, width='stretch', hide_index=True)
    st.caption(f"{len(df)} supplier(s).")


def page_add_product():
    st.title("➕ Add New Product")
    if not require_connection():
        return

    with st.form("add_product_form", clear_on_submit=True):
        name = st.text_input("Product name")
        category = st.text_input("Category")
        col1, col2 = st.columns(2)
        price = col1.number_input("Unit price (₹)", min_value=0.01, step=1.0, format="%.2f")
        reorder_lvl = col2.number_input("Reorder level", min_value=0, value=10, step=1)
        submitted = st.form_submit_button("Add Product", type="primary")

    if submitted:
        if not name.strip():
            st.error("Product name is required.")
        elif price <= 0:
            st.error("Unit price must be greater than 0.")
        else:
            try:
                pid = add_product(name.strip(), category.strip(), price, int(reorder_lvl))
                st.success(f"'{name}' created — product_id = {pid}")
            except InventoryError as e:
                st.error(str(e))


def page_record_sale():
    st.title("🧾 Record Sale")
    if not require_connection():
        return
    try:
        lookup = reports.get_products_lookup()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    if lookup.empty:
        st.info("No products yet. Add one from **➕ Add Product** first.")
        return

    options = product_options(lookup)
    choice = st.selectbox("Product", list(options.keys()))
    pid = options[choice]
    current = lookup[lookup["ID"] == pid].iloc[0]

    col1, col2 = st.columns(2)
    qty = col1.number_input("Quantity", min_value=1, step=1, value=1)
    price = col2.number_input(
        "Sale price (₹)", min_value=0.01, step=1.0,
        value=float(current["Unit Price (₹)"]), format="%.2f",
    )
    st.caption(f"Current stock: {int(current['Stock'])} units")

    if st.button("Record Sale", type="primary"):
        try:
            sell_product(pid, int(qty), float(price))
            st.success(f"Sale recorded: -{int(qty)} units of {current['Name']} @ ₹{price:.2f}")
            st.rerun()
        except InventoryError as e:
            st.error(str(e))


def page_receive_purchase():
    st.title("📥 Receive Purchase / Restock")
    if not require_connection():
        return
    try:
        lookup = reports.get_products_lookup()
        suppliers = reports.get_suppliers()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    if lookup.empty:
        st.info("No products yet. Add one from **➕ Add Product** first.")
        return
    if suppliers.empty:
        st.warning("No suppliers found in the database.")
        return

    options = product_options(lookup)
    choice = st.selectbox("Product", list(options.keys()))
    pid = options[choice]
    current = lookup[lookup["ID"] == pid].iloc[0]

    supplier_options = {
        f"{int(r.ID)} — {r.Company}": int(r.ID) for r in suppliers.itertuples()
    }
    supplier_choice = st.selectbox("Supplier", list(supplier_options.keys()))
    sid = supplier_options[supplier_choice]

    col1, col2 = st.columns(2)
    qty = col1.number_input("Quantity received", min_value=1, step=1, value=1)
    cost = col2.number_input("Cost price per unit (₹)", min_value=0.01, step=1.0, format="%.2f")
    st.caption(f"Current stock: {int(current['Stock'])} units")

    if st.button("Receive Stock", type="primary"):
        try:
            receive_stock(pid, sid, int(qty), float(cost))
            st.success(f"Received +{int(qty)} units of {current['Name']}.")
            st.rerun()
        except InventoryError as e:
            st.error(str(e))


def page_bulk_sale():
    st.title("🛒 Bulk Sale")
    if not require_connection():
        return
    try:
        lookup = reports.get_products_lookup()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    if lookup.empty:
        st.info("No products yet. Add one from **➕ Add Product** first.")
        return

    mode = st.radio(
        "Mode",
        ["All-or-nothing (single transaction)", "With savepoints (skip failed items)"],
        help=(
            "All-or-nothing: if ANY line item fails (e.g. insufficient stock), "
            "the entire batch is rolled back. "
            "Savepoints: failed line items are skipped; the rest still commit."
        ),
    )

    options = [f"{int(r.ID)} — {r.Name}" for r in lookup.itertuples()]
    default_rows = pd.DataFrame(
        [{"Product": None, "Quantity": 1, "Sale Price (₹)": 0.0}]
    )
    edited = st.data_editor(
        default_rows,
        num_rows="dynamic",
        width='stretch',
        hide_index=True,
        key="bulk_sale_editor",
        column_config={
            "Product": st.column_config.SelectboxColumn(
                "Product", options=options, required=True
            ),
            "Quantity": st.column_config.NumberColumn(
                "Quantity", min_value=1, step=1, required=True
            ),
            "Sale Price (₹)": st.column_config.NumberColumn(
                "Sale Price (₹)", min_value=0.0, step=1.0, format="%.2f", required=True
            ),
        },
    )

    if st.button("Submit Bulk Sale", type="primary"):
        rows = edited.dropna(subset=["Product", "Quantity", "Sale Price (₹)"])
        items = []
        for _, r in rows.iterrows():
            pid = int(str(r["Product"]).split("—")[0].strip())
            items.append((pid, int(r["Quantity"]), float(r["Sale Price (₹)"])))

        if not items:
            st.warning("Add at least one item.")
        elif mode.startswith("All-or-nothing"):
            try:
                n = bulk_sale(items)
                st.success(f"{n} item(s) committed.")
                st.rerun()
            except InventoryError as e:
                st.error(f"Entire batch rolled back. Reason: {e}")
        else:
            try:
                success, failed = bulk_sale_with_savepoints(items)
                st.success(f"Committed: {len(success)} | Skipped: {len(failed)}")
                for fail_pid, msg in failed:
                    st.warning(f"Product {fail_pid} skipped — {msg}")
                if success:
                    st.rerun()
            except InventoryError as e:
                st.error(f"Critical failure, full rollback: {e}")


def page_audit_trail():
    st.title("🗂️ Audit Trail")
    if not require_connection():
        return
    try:
        lookup = reports.get_products_lookup()
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    pid = None
    if not lookup.empty:
        scope = st.radio("Scope", ["All products", "Single product"], horizontal=True)
        if scope == "Single product":
            options = product_options(lookup)
            choice = st.selectbox("Product", list(options.keys()))
            pid = options[choice]

    try:
        df = reports.get_audit_trail(pid)
    except psycopg2.Error as e:
        st.error(f"Query failed: {e}")
        return

    if df.empty:
        st.info("No audit entries yet.")
    else:
        st.dataframe(df, width='stretch', hide_index=True)
        st.caption(f"{len(df)} audit entr{'y' if len(df) == 1 else 'ies'}.")


def page_settings():
    st.title("⚙️ Settings")

    st.subheader("1. Database connection")
    cfg = db.get_current_config()
    with st.form("conn_form"):
        col1, col2 = st.columns(2)
        host = col1.text_input("Host", cfg["host"])
        port = col2.number_input("Port", value=int(cfg["port"]), step=1)
        dbname = st.text_input("Database name", cfg["dbname"])
        col3, col4 = st.columns(2)
        user = col3.text_input("User", cfg["user"])
        password = col4.text_input("Password", cfg["password"], type="password")
        save = st.form_submit_button("Save & Connect", type="primary")

    if save:
        new_cfg = {
            "host": host.strip(), "port": int(port), "dbname": dbname.strip(),
            "user": user.strip(), "password": password,
        }
        db.configure(new_cfg)
        refresh_connection_status()
        if st.session_state.conn_ok:
            st.success(st.session_state.conn_msg)
        else:
            st.error(st.session_state.conn_msg)

    if st.session_state.conn_ok:
        st.markdown(
            '<span class="status-pill status-ok">● Connected</span>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<span class="status-pill status-bad">● Not connected</span>',
            unsafe_allow_html=True,
        )
        st.caption(st.session_state.conn_msg)

    st.divider()
    st.subheader("2. Database setup")
    st.caption(
        "Use this once to provision the database: create it (if missing) and run "
        "the SQL files that create tables, stored procedures, triggers, functions, "
        "the dashboard view, and seed data."
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Create database if missing"):
            try:
                msg = setup.create_database_if_missing(db.get_current_config())
                st.success(msg)
                refresh_connection_status()
            except Exception as e:
                st.error(f"Could not create database: {e}")

    with col2:
        already = False
        try:
            already = setup.schema_exists(db.get_current_config())
        except Exception:
            pass
        label = "Re-initialize schema (⚠ erases data)" if already else "Initialize schema"
        confirm = True
        if already:
            confirm = st.checkbox("I understand this will erase all existing data")
        if st.button(label, disabled=(already and not confirm)):
            try:
                log = setup.initialize_schema(db.get_current_config())
                st.success("Schema initialized.")
                st.code("\n".join(log))
                refresh_connection_status()
            except Exception as e:
                st.error(f"Setup failed: {e}")

    st.divider()
    st.caption(
        "Tip: for a permanent setup, set DB_HOST / DB_PORT / DB_NAME / DB_USER / "
        "DB_PASSWORD as environment variables, or add them to `.streamlit/secrets.toml`, "
        "before launching the app."
    )


PAGE_FUNCS = {
    "📊 Dashboard": page_dashboard,
    "📦 Stock Levels": page_stock_levels,
    "⚠️ Low Stock Alerts": page_low_stock,
    "🚚 Suppliers": page_suppliers,
    "➕ Add Product": page_add_product,
    "🧾 Record Sale": page_record_sale,
    "📥 Receive Purchase": page_receive_purchase,
    "🛒 Bulk Sale": page_bulk_sale,
    "🗂️ Audit Trail": page_audit_trail,
    "⚙️ Settings": page_settings,
}

PAGE_FUNCS[page]()
