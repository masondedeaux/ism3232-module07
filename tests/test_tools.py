import pytest

import database
from tools import CardShopTools


@pytest.fixture
def tools(tmp_path):
    db_file = tmp_path / "shop.db"
    database.create_tables(db_file)
    return CardShopTools(db_file)


def customer(text):
    return [{"role": "user", "content": text}]


def test_base_set_pikachu_from_a_sentence(tools):
    question = "Do you have the Base Set Pikachu in stock?"
    reply = tools.run(
        "check_stock", {"card_name": question, "set_name": question}, customer(question)
    )
    assert reply == "We have 3 copies of Base Set Pikachu (#58) in stock."


def test_stock_distinguishes_unknown_and_sold_out_cards(tools):
    assert "out of stock" in tools.check_stock("Charmander", "Base Set")
    assert "couldn't find" in tools.check_stock("Psyduck", "Base Set")
    assert "couldn't find" in tools.check_stock("Pikachu", "Jungle")


def test_printed_number_disambiguates_two_printings(tools):
    database.change(
        tools.db_file,
        "INSERT INTO inventory VALUES (?, ?, ?, ?)",
        ("Base Set", "59", "Pikachu", 1),
    )
    assert "Which printed card number" in tools.check_stock("Pikachu", "Base Set")
    assert "1 copy" in tools.check_stock("Pikachu", "Base Set", "#59")
    assert "couldn't find" in tools.check_stock("Pikachu", "Base Set", "44")


def test_pickup_from_a_sentence(tools):
    question = "Is my order p1001 ready?"
    reply = tools.run("check_pickup", {"order_id": question}, customer(question))
    assert "P1001: ready" in reply and "2026-12-02" in reply


def test_only_customer_tools_are_exposed(tools):
    assert {method.__name__ for method in tools.tool_list()} == {
        "check_stock",
        "check_pickup",
        "request_pickup_change",
        "check_request",
    }
    assert "no tool" in tools.run("approve_request", {"number": "1"}, customer("1"))


def test_change_waits_and_can_be_checked(tools):
    args = {"order_id": "P1002", "new_date": "2026-12-05"}
    reply = tools.run(
        "request_pickup_change", args, customer("Move p1002 to 2026-12-05.")
    )
    assert "Request 1" in reply and "2026-12-03" in reply
    assert len(database.waiting_requests(tools.db_file)) == 1
    assert database.find_order(tools.db_file, "P1002")["pickup_date"] == "2026-12-03"
    reply = tools.run("check_request", {"number": 1}, customer("Any update on #1?"))
    assert "waiting" in reply
    database.approve_request(tools.db_file, 1)
    assert "approved" in tools.check_request("1")


@pytest.mark.parametrize(
    "question,args",
    [
        ("Move P1002.", {"order_id": "P1002"}),
        ("Move my pickup to 2026-12-05.", {"new_date": "2026-12-05"}),
        ("Move P10020 to 2026-12-05.", {"order_id": "P1002", "new_date": "2026-12-05"}),
        ("Move P1002 to 2026-12-05.", {"order_id": "P1002", "new_date": "2026-12-06"}),
    ],
)
def test_missing_or_invented_change_never_writes(tools, question, args):
    history = customer(question) + [
        {"role": "assistant", "content": "P1002 2026-12-06"}
    ]
    tools.run("request_pickup_change", args, history)
    assert database.waiting_requests(tools.db_file) == []


def test_model_cannot_guess_a_request_number(tools):
    assert "What's the request number" in tools.run(
        "check_request", {"number": 1}, customer("Check 11")
    )
    assert "request number" in tools.check_request("9" * 30)
