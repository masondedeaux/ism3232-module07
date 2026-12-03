import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path


def connect(db_file):
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query_all(db_file, sql, values=()):
    with closing(connect(db_file)) as conn:
        return [dict(row) for row in conn.execute(sql, values)]


def query_one(db_file, sql, values=()):
    with closing(connect(db_file)) as conn:
        row = conn.execute(sql, values).fetchone()
        return dict(row) if row is not None else None


def change(db_file, sql, values=()):
    with closing(connect(db_file)) as conn, conn:
        return conn.execute(sql, values).lastrowid


def create_tables(db_file):
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with closing(connect(db_file)) as conn:
        conn.executescript(schema)


def find_card(db_file, set_name, card_number):
    return query_one(
        db_file,
        "SELECT * FROM inventory WHERE set_name = ? AND card_number = ?",
        (set_name, card_number),
    )


def find_printings(db_file, card_name, set_name):
    return query_all(
        db_file,
        "SELECT * FROM inventory WHERE card_name = ? AND set_name = ? ORDER BY card_number",
        (card_name, set_name),
    )


def card_catalog(db_file):
    return query_all(db_file, "SELECT DISTINCT card_name, set_name FROM inventory")


def all_inventory(db_file):
    """List individual printings and their stock for the staff form."""
    return query_all(
        db_file,
        "SELECT set_name, card_number, card_name, stock FROM inventory "
        "ORDER BY set_name, card_name, card_number",
    )


def set_card_stock(db_file, set_name, card_number, stock):
    """Set the count for one printing. Return whether it exists."""
    with closing(connect(db_file)) as conn, conn:
        updated = conn.execute(
            "UPDATE inventory SET stock = ? WHERE set_name = ? AND card_number = ?",
            (stock, set_name, card_number),
        )
        return updated.rowcount == 1


def find_order(db_file, order_id):
    return query_one(
        db_file, "SELECT * FROM pickup_orders WHERE order_id = ?", (order_id,)
    )


def all_orders(db_file):
    return query_all(db_file, "SELECT * FROM pickup_orders ORDER BY order_id")


def status_report(db_file):
    """Count pickup orders in each status for the staff report."""
    return query_all(
        db_file,
        "SELECT status, COUNT(*) AS orders FROM pickup_orders "
        "GROUP BY status ORDER BY status",
    )


def add_change_request(db_file, order_id, new_date):
    try:
        valid_date = date.fromisoformat(new_date).isoformat() == new_date
    except (TypeError, ValueError):
        valid_date = False
    if not valid_date:
        raise ValueError("Use a valid date in YYYY-MM-DD format.")

    with closing(connect(db_file)) as conn, conn:
        cursor = conn.execute(
            """INSERT INTO change_requests (order_id, new_value)
               SELECT order_id, ? FROM pickup_orders
               WHERE order_id = ? AND status <> 'picked_up'""",
            (new_date, order_id),
        )
        if cursor.rowcount == 0:
            raise ValueError(
                "That pickup order is missing or has already been picked up."
            )
        return cursor.lastrowid


def find_request(db_file, number):
    return query_one(
        db_file, "SELECT * FROM change_requests WHERE number = ?", (number,)
    )


def waiting_requests(db_file):
    return query_all(
        db_file,
        "SELECT * FROM change_requests WHERE status = 'waiting' ORDER BY number",
    )


def _decide_request(db_file, number, decision):
    with closing(connect(db_file)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        request = conn.execute(
            "SELECT * FROM change_requests WHERE number = ?", (number,)
        ).fetchone()
        if request is None:
            return f"There is no request {number}."
        if request["status"] != "waiting":
            return f"Request {number} is already {request['status']}."
        if decision == "approved":
            updated = conn.execute(
                "UPDATE pickup_orders SET pickup_date = ? WHERE order_id = ? AND status <> 'picked_up'",
                (request["new_value"], request["order_id"]),
            )
            if updated.rowcount == 0:
                return f"The order is already picked up. Request {number} is still waiting."
        conn.execute(
            "UPDATE change_requests SET status = ? WHERE number = ?", (decision, number)
        )
        return f"Request {number} {decision}."


def approve_request(db_file, number):
    return _decide_request(db_file, number, "approved")


def reject_request(db_file, number):
    return _decide_request(db_file, number, "rejected")
