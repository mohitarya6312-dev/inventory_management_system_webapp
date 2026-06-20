# main.py
# TechMart Inventory Management System — CLI
# ADBMS Day 05 | Mohit Kumar | 23BAI70230
# ─────────────────────────────────────────────────────────────

from src.inventory import (
    add_product, sell_product, receive_stock,
    bulk_sale, bulk_sale_with_savepoints
)
from src.reports import (
    show_stock_levels, low_stock_alert,
    show_audit_trail, show_dashboard, show_suppliers
)

BANNER = """
╔══════════════════════════════════════════════════════╗
║      TechMart — Inventory Management System          ║
║      ADBMS Day 05 | Python + PostgreSQL              ║
║      Mohit Kumar | 23BAI70230                        ║
╚══════════════════════════════════════════════════════╝
"""

MENU = """
  ┌─────────────────────────────────────┐
  │  1.  View All Stock Levels          │
  │  2.  Low Stock Alert                │
  │  3.  Inventory Dashboard            │
  │  4.  View Suppliers                 │
  │  5.  Add New Product                │
  │  6.  Record Sale                    │
  │  7.  Receive Purchase / Restock     │
  │  8.  Bulk Sale (all-or-nothing)     │
  │  9.  Bulk Sale (with savepoints)    │
  │  10. View Audit Trail (All)         │
  │  11. View Audit Trail (By Product)  │
  │  0.  Exit                           │
  └─────────────────────────────────────┘
"""


def _int(prompt):
    return int(input(f"  {prompt}: ").strip())

def _float(prompt):
    return float(input(f"  {prompt}: ").strip())

def _str(prompt):
    return input(f"  {prompt}: ").strip()


def handle_bulk(with_savepoints=False):
    print("  Enter items (leave product_id blank to finish):")
    items = []
    while True:
        pid_str = input("    product_id (or Enter to done): ").strip()
        if not pid_str:
            break
        try:
            pid = int(pid_str)
            qty = int(input("    quantity  : ").strip())
            prc = float(input("    sale price: ").strip())
            items.append((pid, qty, prc))
        except ValueError:
            print("    Invalid input, skipping row.")
    if not items:
        print("  No items entered.")
        return
    if with_savepoints:
        bulk_sale_with_savepoints(items)
    else:
        bulk_sale(items)


def run():
    print(BANNER)
    while True:
        print(MENU)
        choice = input("  Enter choice: ").strip()
        print()
        try:
            if   choice == "1":  show_stock_levels()
            elif choice == "2":  low_stock_alert()
            elif choice == "3":  show_dashboard()
            elif choice == "4":  show_suppliers()
            elif choice == "5":
                name    = _str("Product name")
                cat     = _str("Category")
                price   = _float("Unit price (₹)")
                reorder = int(input("  Reorder level [10]: ").strip() or 10)
                add_product(name, cat, price, reorder)
            elif choice == "6":
                pid = _int("Product ID")
                qty = _int("Quantity")
                prc = _float("Sale price (₹)")
                sell_product(pid, qty, prc)
            elif choice == "7":
                show_suppliers()
                pid = _int("Product ID")
                sid = _int("Supplier ID")
                qty = _int("Quantity received")
                cst = _float("Cost price per unit (₹)")
                receive_stock(pid, sid, qty, cst)
            elif choice == "8":  handle_bulk(with_savepoints=False)
            elif choice == "9":  handle_bulk(with_savepoints=True)
            elif choice == "10": show_audit_trail()
            elif choice == "11":
                pid = _int("Product ID")
                show_audit_trail(pid)
            elif choice == "0":
                print("  Goodbye!\n")
                break
            else:
                print("  Invalid choice. Try again.")
        except (ValueError, TypeError):
            print("  [INPUT ERROR] Please enter valid numbers.\n")
        except Exception:
            print()  # error already printed inside module


if __name__ == "__main__":
    run()
