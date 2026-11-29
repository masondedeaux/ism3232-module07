import pytest

import database
from agent import SupportChatbot
from fake_model import FakeModel
from fallback_model import FallbackModel
from keyword_model import KeywordModel
from settings import INSTRUCTIONS
from tools import CardShopTools


@pytest.fixture
def bot(tmp_path):
    path = tmp_path / "shop.db"
    database.create_tables(path)
    return SupportChatbot(
        "Card Shop", INSTRUCTIONS, CardShopTools(path), KeywordModel()
    )


def test_stock_uses_the_database_when_the_model_is_offline(bot):
    database.change(
        bot.tools.db_file,
        "UPDATE inventory SET stock = ? WHERE card_name = ?",
        (2, "Pikachu"),
    )
    bot.model = FallbackModel(FakeModel([None, None]), KeywordModel())
    reply = bot.respond("Do you have the Base Set Pikachu card in stock?")
    assert "2 copies" in reply
    assert bot.history[1]["tool_name"] == "check_stock"


def test_customer_can_supply_missing_pickup_id(bot):
    assert "pickup order ID" in bot.respond("Is my order ready?")
    assert "P1001: ready" in bot.respond("P1001")


@pytest.mark.parametrize(
    "first,second",
    [
        ("Move my pickup to 2026-12-05.", "P1002"),
        ("Can I reschedule P1002?", "2026-12-05"),
    ],
)
def test_change_waits_for_both_details(bot, first, second):
    bot.respond(first)
    assert database.waiting_requests(bot.tools.db_file) == []
    assert "Request 1" in bot.respond(second)
    assert "waiting" in bot.respond("Check request #1.")
    assert len(database.waiting_requests(bot.tools.db_file)) == 1
    assert (
        database.find_order(bot.tools.db_file, "P1002")["pickup_date"] == "2026-12-03"
    )


def test_model_cannot_invent_a_date(bot):
    bot.model = FakeModel(
        [
            {
                "tool": "request_pickup_change",
                "arguments": {"order_id": "P1002", "new_date": "2026-12-05"},
            }
        ]
    )
    assert "What date" in bot.respond("Can I move pickup order P1002?")
    assert database.waiting_requests(bot.tools.db_file) == []


def test_change_runs_once(bot):
    reply = bot.respond("Can I move P1002 to 2026-12-05?")
    assert "still scheduled for 2026-12-03" in reply
    assert len(database.waiting_requests(bot.tools.db_file)) == 1


@pytest.mark.parametrize(
    "message",
    [
        "I was charged twice. Can I get a refund?",
        "My number is " + "0000 " * 3 + "0000",
    ],
)
def test_payment_handoff_precedes_model_and_history(bot, message):
    bot.model = FakeModel([])
    assert "shop staff" in bot.respond(message)
    assert bot.model.calls == 0
    assert message not in str(bot.history)
    assert len(bot.history) == 2
    assert database.waiting_requests(bot.tools.db_file) == []
