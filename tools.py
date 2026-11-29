import re

import database


class CardShopTools:
    def __init__(self, db_file):
        self.db_file = db_file

    def tool_list(self):
        return [
            self.check_stock,
            self.check_pickup,
            self.request_pickup_change,
            self.check_request,
        ]

    def clean(self, arguments, key):
        """Return one argument as text without extra spaces, or "" if it is missing."""
        return str(arguments.get(key, "")).strip()

    def words(self, text):
        """Return text in lower case as whole words, without ?.!,# around each word."""
        cleaned = []
        for word in text.lower().split():
            cleaned.append(word.strip("?.!,#"))
        return " " + " ".join(cleaned) + " "

    def customer_said(self, history, text):
        """Return True if the customer typed text as whole words."""
        wanted = self.words(text)
        for message in history:
            if message["role"] == "user" and wanted in self.words(message["content"]):
                return True
        return False

    def check_stock(
        self, card_name: str, set_name: str, card_number: str | None = None
    ):
        """Look up the available copies of a trading card.

        Args:
            card_name: Card name, such as Pikachu.
            set_name: Printed set name, such as Base Set.
            card_number: Optional printed number to identify a specific printing.
        """
        if not card_name or not set_name:
            return "Which card name and set should I check?"
        matches = [
            row
            for row in database.card_catalog(self.db_file)
            if self.words(row["card_name"]) in self.words(card_name)
            and self.words(row["set_name"]) in self.words(set_name)
        ]
        if not matches:
            return "I couldn't find that card and set in the inventory."
        if len(matches) > 1:
            return "Which one card and set should I check?"
        card = matches[0]
        printings = database.find_printings(
            self.db_file, card["card_name"], card["set_name"]
        )
        if card_number:
            printings = [
                row
                for row in printings
                if row["card_number"].casefold() == card_number.lstrip("#").casefold()
            ]
        if not printings:
            return "I couldn't find that card number for this card and set."
        if len(printings) > 1:
            return "Which printed card number do you have?"
        row = printings[0]
        label = f"{row['set_name']} {row['card_name']} (#{row['card_number']})"
        if row["stock"] == 0:
            return f"{label} is out of stock."
        unit = "copy" if row["stock"] == 1 else "copies"
        return f"We have {row['stock']} {unit} of {label} in stock."

    def order_id_in(self, text):
        ids = {
            word.upper()
            for word in self.words(text).split()
            if re.fullmatch(r"p[0-9]{4}", word)
        }
        return ids.pop() if len(ids) == 1 else ""

    def check_pickup(self, order_id: str):
        """Look up a pickup order's status and scheduled date.

        Args:
            order_id: The pickup ID, such as P1001.
        """
        order_id = self.order_id_in(order_id)
        if not order_id:
            return "What's the pickup order ID? It looks like P1001."
        order = database.find_order(self.db_file, order_id)
        if order is None:
            return f"I couldn't find pickup order {order_id}."
        status = order["status"].replace("_", " ")
        return f"Order {order_id}: {status}. Scheduled pickup: {order['pickup_date']}."

    def request_pickup_change(self, order_id: str, new_date: str):
        """Ask staff to reschedule an existing pickup.

        Args:
            order_id: The pickup ID.
            new_date: The requested date in YYYY-MM-DD format.
        """
        order_id = self.order_id_in(order_id)
        order = database.find_order(self.db_file, order_id)
        try:
            number = database.add_change_request(self.db_file, order_id, new_date)
        except ValueError as error:
            return str(error)
        return f"Request {number} is waiting for staff. Order {order_id} is still scheduled for {order['pickup_date']}."

    def check_request(self, number: str):
        """Look up a staff decision by request number.

        Args:
            number: The request number, such as 1.
        """
        digits = str(number).strip().lstrip("#")
        if not re.fullmatch(r"[0-9]{1,19}", digits) or int(digits) > 2**63 - 1:
            return "What's the request number? It looks like 1."
        request = database.find_request(self.db_file, int(digits))
        if request is None:
            return f"There is no request {digits}."
        return (
            f"Request {digits} for order {request['order_id']} is {request['status']}."
        )

    def run(self, name, arguments, history):
        """Call only customer tools, using details supplied by the customer."""
        if name not in {tool.__name__ for tool in self.tool_list()}:
            return f"There is no tool named {name}."
        if not isinstance(arguments, dict):
            return "Please provide the details for this lookup."
        arguments = {
            key: value for key, value in arguments.items() if value is not None
        }
        if name == "check_stock":
            card = self.clean(arguments, "card_name")
            card_set = self.clean(arguments, "set_name")
            number = self.clean(arguments, "card_number")
            if (
                not card
                or not card_set
                or not all(
                    self.customer_said(history, part) for part in (card, card_set)
                )
            ):
                return "Which card name and set should I check?"
            if number and not self.customer_said(history, number):
                return "What's the printed card number?"
            return self.check_stock(card, card_set, number)
        if name == "check_request":
            number = self.clean(arguments, "number")
            if not number or not self.customer_said(history, number):
                return "What's the request number?"
            return self.check_request(number)
        order_id = self.order_id_in(self.clean(arguments, "order_id"))
        if not order_id or not self.customer_said(history, order_id):
            return "What's the pickup order ID? It looks like P1001."
        if name == "check_pickup":
            return self.check_pickup(order_id)
        new_date = self.clean(arguments, "new_date")
        if not new_date or not self.customer_said(history, new_date):
            return "What date would you like? Use YYYY-MM-DD."
        return self.request_pickup_change(order_id, new_date)
