"""Module A — tightly coupled to Module B's internal state."""

from module_b import process_order, _apply_discount


# ISSUE: accesses module_b's private attribute
DB_CONNECTION = "sqlite:///orders.db"


def create_order(customer_id: int, items: list) -> dict:
    # ISSUE: hardcoded dependency on module_b's internal function
    total = sum(item["price"] for item in items)
    discounted = _apply_discount(total, customer_id)  # accessing private API

    # ISSUE: Module A knows about Module B's DB schema
    order = {
        "customer_id": customer_id,
        "items": items,
        "total": discounted,
        "status": "pending",
    }

    # ISSUE: directly inserts into Module B's database
    _save_order_to_db(order)
    return order


def _save_order_to_db(order):
    """Direct DB interaction — tightly coupled to schema."""
    import sqlite3
    conn = sqlite3.connect("orders.db")
    conn.execute(
        "INSERT INTO orders (customer_id, items, total, status) VALUES (?, ?, ?, ?)",
        (order["customer_id"], str(order["items"]), order["total"], order["status"]),
    )
    conn.commit()
    conn.close()
