import pytest

import database


@pytest.fixture
def db_file(tmp_path):
    path = tmp_path / "cards.db"
    database.create_tables(path)
    return path


def test_status_report_counts_pickup_orders(db_file):
    assert database.status_report(db_file) == [
        {"status": "picked_up", "orders": 1},
        {"status": "preparing", "orders": 2},
        {"status": "ready", "orders": 2},
    ]


def test_seeding_twice_keeps_current_stock(db_file):
    database.change(
        db_file,
        "UPDATE inventory SET stock = ? WHERE set_name = ? AND card_number = ?",
        (1, "Base Set", "58"),
    )
    database.create_tables(db_file)
    assert len(database.card_catalog(db_file)) == 5
    assert len(database.all_orders(db_file)) == 5
    assert database.find_card(db_file, "base set", "58")["stock"] == 1


def test_set_card_stock_updates_selected_printing(db_file):
    assert database.set_card_stock(db_file, "Base Set", "58", 8)
    assert database.find_card(db_file, "Base Set", "58")["stock"] == 8


def test_set_card_stock_leaves_other_printings_alone(db_file):
    database.change(
        db_file,
        "INSERT INTO inventory (set_name, card_number, card_name, stock) "
        "VALUES (?, ?, ?, ?)",
        ("Test Set", "58", "Pikachu", 1),
    )
    others = [
        row
        for row in database.all_inventory(db_file)
        if (row["set_name"], row["card_number"]) != ("Base Set", "58")
    ]
    database.set_card_stock(db_file, "Base Set", "58", 0)
    assert len(others) == 5
    for row in others:
        assert database.find_card(db_file, row["set_name"], row["card_number"]) == row


@pytest.mark.parametrize("order_id", ["P100", "P1001 SELECT", "P1001'"])
def test_order_lookup_requires_exact_id(db_file, order_id):
    assert database.find_order(db_file, order_id) is None


def test_request_waits_until_approved(db_file):
    number = database.add_change_request(db_file, "P1002", "2026-12-05")
    assert database.waiting_requests(db_file) == [
        database.find_request(db_file, number)
    ]
    assert database.find_order(db_file, "P1002")["pickup_date"] == "2026-12-03"
    assert database.approve_request(db_file, number) == f"Request {number} approved."
    assert database.find_order(db_file, "P1002")["pickup_date"] == "2026-12-05"
    assert "already approved" in database.approve_request(db_file, number)
    assert database.waiting_requests(db_file) == []


def test_rejection_keeps_pickup_date(db_file):
    number = database.add_change_request(db_file, "P1002", "2026-12-05")
    assert database.reject_request(db_file, number) == f"Request {number} rejected."
    assert "already rejected" in database.approve_request(db_file, number)
    assert database.find_order(db_file, "P1002")["pickup_date"] == "2026-12-03"


@pytest.mark.parametrize(
    "order_id,new_date",
    [
        ("P9999", "2026-12-05"),
        ("P1005", "2026-12-05"),
        ("P1002", "2026-02-30"),
        ("P1002", "20261205"),
    ],
)
def test_invalid_change_leaves_queue_empty(db_file, order_id, new_date):
    with pytest.raises(ValueError):
        database.add_change_request(db_file, order_id, new_date)
    assert database.waiting_requests(db_file) == []


def test_staff_cannot_reschedule_a_completed_pickup(db_file):
    number = database.add_change_request(db_file, "P1002", "2026-12-05")
    database.change(
        db_file,
        "UPDATE pickup_orders SET status = ? WHERE order_id = ?",
        ("picked_up", "P1002"),
    )
    assert "still waiting" in database.approve_request(db_file, number)
    assert database.find_order(db_file, "P1002")["pickup_date"] == "2026-12-03"
