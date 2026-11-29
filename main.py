import argparse

import database
from agent import SupportChatbot
from keyword_model import KeywordModel
from settings import DB_FILE, INSTRUCTIONS, MODEL_NAME
from tools import CardShopTools


def staff_review(db_file):
    print("Staff review")
    for request in database.waiting_requests(db_file):
        number = request["number"]
        print(
            f"Request {number}: move pickup {request['order_id']} to {request['new_value']}."
        )
        answer = input("Approve? yes, no, or Enter to leave waiting: ").strip().lower()
        if answer == "yes":
            print(database.approve_request(db_file, number))
        elif answer == "no":
            print(database.reject_request(db_file, number))
        else:
            print(f"Request {number} is still waiting.")

    print("Scheduled pickups")
    for order in database.all_orders(db_file):
        print(order["order_id"], order["pickup_date"], order["status"])


def main():
    parser = argparse.ArgumentParser(description="Card shop pickup and inventory chat")
    parser.add_argument(
        "--ollama", action="store_true", help="try the local Ollama model first"
    )
    args = parser.parse_args()
    model = KeywordModel()
    if args.ollama:
        from fallback_model import FallbackModel
        from ollama_model import OllamaModel

        model = FallbackModel(OllamaModel(MODEL_NAME), model)

    database.create_tables(DB_FILE)
    bot = SupportChatbot("Card Shop", INSTRUCTIONS, CardShopTools(DB_FILE), model)
    print("Ask about card stock or a pickup order. Type quit to start staff review.")
    while True:
        message = input("You: ").strip()
        if message.lower() == "quit":
            break
        if message:
            print(f"{bot.name}: {bot.respond(message)}")
    print(f"Messages in this conversation: {len(bot.history)}")
    staff_review(DB_FILE)


if __name__ == "__main__":
    main()
