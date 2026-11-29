import re


class KeywordModel:
    """Handle common card shop questions when the local model is unavailable."""

    def decide(self, instructions, history, tools):
        last = history[-1]
        if last["role"] == "tool":
            return {"text": last["content"]}

        text = last["content"].strip()
        lower = text.casefold()
        order = re.search(r"\bp[0-9]{4}\b", text, re.IGNORECASE)
        day = re.search(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}\b", text)
        # Continue a date change only when the reply supplies the missing detail.
        if (
            len(history) >= 3
            and history[-3].get("tool_name") == "request_pickup_change"
        ):
            previous = history[-3]
            args = previous["arguments"].copy()
            if (
                previous["content"].startswith("What's the pickup order ID")
                and order
                and not day
                and order.group().lower() == lower.strip(".!?")
            ):
                args["order_id"] = order.group()
                return {"tool": "request_pickup_change", "arguments": args}
            if (
                previous["content"].startswith("What date would you like")
                and day
                and day.group() == lower.strip(".!?")
            ):
                args["new_date"] = day.group()
                return {"tool": "request_pickup_change", "arguments": args}
        if re.search(r"\b(move|reschedule|change)\b", lower) and (
            order or "pickup" in lower or "order" in lower
        ):
            return {
                "tool": "request_pickup_change",
                "arguments": {"order_id": text, "new_date": day.group() if day else ""},
            }
        if "request" in lower:
            number = re.search(r"\b[0-9]+\b", text)
            return {
                "tool": "check_request",
                "arguments": {"number": number.group() if number else ""},
            }
        if any(
            word in lower for word in ("stock", "do you have", "copies", "available")
        ):
            args = {"card_name": text, "set_name": text}
            printed = re.search(r"#(\w+)", text)
            if printed:
                args["card_number"] = printed.group(1)
            return {"tool": "check_stock", "arguments": args}
        if order or "pickup" in lower or "order" in lower:
            return {"tool": "check_pickup", "arguments": {"order_id": text}}
        return {
            "text": "I can check card stock, pickup orders, and pickup date requests."
        }
