# agent.py
import re

HANDOFF_WORDS = ("payment", "refund", "charged twice", "credit card", "debit card")
CARD_NUMBER = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
MAX_TOOL_ROUNDS = 3


class SupportChatbot:
    """Use the model to choose a tool and the shop tools to check its arguments."""

    def __init__(self, name, instructions, tools, model):
        self.name = name
        self.instructions = instructions
        self.tools = tools
        self.model = model
        self.history = []

    def needs_human(self, text):
        text = " ".join(text.casefold().split())
        return any(word in text for word in HANDOFF_WORDS) or bool(
            CARD_NUMBER.search(text)
        )

    def respond(self, user_message):
        if self.needs_human(user_message):
            self.history.append(
                {"role": "user", "content": "[Payment question withheld]"}
            )
            reply = "Please speak with shop staff about payments or refunds."
        else:
            self.history.append({"role": "user", "content": user_message})
            reply = self.model_reply()
        self.history.append({"role": "assistant", "content": reply})
        return reply

    def model_reply(self):
        for _ in range(MAX_TOOL_ROUNDS):
            decision = self.model.decide(
                self.instructions, self.history, self.tools.tool_list()
            )
            if not decision:
                return "I couldn't answer that. Please ask shop staff."
            if "text" in decision:
                return decision["text"]
            name = decision["tool"]
            arguments = decision["arguments"]
            result = self.tools.run(name, arguments, self.history)
            self.history.append(
                {
                    "role": "tool",
                    "tool_name": name,
                    "arguments": arguments,
                    "content": result,
                }
            )
            # A change has a final receipt or a question. A second call could file it twice.
            if name == "request_pickup_change":
                return result
        return "I couldn't finish that lookup. Please ask shop staff."

    def count_user_messages(self):
        return sum(message["role"] == "user" for message in self.history)
