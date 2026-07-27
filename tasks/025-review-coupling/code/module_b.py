"""Module B — tightly coupled to Module A's internal state."""

from module_a import DB_CONNECTION, _save_order_to_db


# ISSUE: Module B references Module A's private DB connection string
CONNECTION_STRING = DB_CONNECTION


def process_order(order_id: int) -> dict:
    # ISSUE: duplicate DB logic from Module A
    import sqlite3
    conn = sqlite3.connect("orders.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return {"error": "Order not found"}

    order = {
        "id": row[0],
        "customer_id": row[1],
        "items": eval(row[2]),  # ISSUE: using eval on DB data
        "total": row[3],
        "status": row[4],
    }

    # ISSUE: Module B calls Module A's private save function
    # circular import behavior — relies on A's internals
    order["status"] = "processed"
    _save_order_to_db(order)  # calling private function from module_a
    return order


def _apply_discount(total: float, customer_id: int) -> float:
    # ISSUE: business logic mixed with DB lookup
    import sqlite3
    conn = sqlite3.connect("orders.db")
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM orders WHERE customer_id = ?", (customer_id,))
    count = cursor.fetchone()[0]
    conn.close()

    if count > 10:
        return total * 0.9  # 10% loyalty discount
    return total
