from server.tools.registry import Tool, ToolError, WrongInputError

# Sample data, until we have a database.
SAMPLE_ORDERS = {
    "1234": {"item": "running shoes", "status": "shipped", "arrives": "Thursday"},
    "5678": {
        "item": "coffee maker",
        "status": "processing",
        "arrives": "next Monday",
    },
}
ORDER_DIGITS = 4
DIGIT_WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
]


class OrderBook:
    """Each call has its own one, so callers never see each other's changes."""

    def __init__(self):
        self.orders = {
            order_id: dict(order) for order_id, order in SAMPLE_ORDERS.items()
        }

    async def get_order_status(self, order_id: str) -> dict:
        order = self.find(order_id)
        return {"order_id": clean_order_id(order_id), **order}

    async def cancel_order(self, order_id: str) -> dict:
        order = self.find_open(order_id)
        order["status"] = "cancelled"
        del order["arrives"]
        return await self.get_order_status(order_id)

    def make_cancel_question(self, order_id: str) -> str:
        order = self.find_open(order_id)  # no question if it cannot be cancelled
        number = spell_digits(clean_order_id(order_id))
        return f"Shall I cancel order {number}, the {order['item']}?"

    def find(self, order_id: str) -> dict:
        number = clean_order_id(order_id)
        if len(number) != ORDER_DIGITS:
            raise WrongInputError(
                f"An order number has {ORDER_DIGITS} digits, "
                f"but we heard {len(number)}: {number or 'none'}."
            )
        order = self.orders.get(number)
        if order is None:
            raise WrongInputError(f"There is no order with the number {number}.")
        return order

    def find_open(self, order_id: str) -> dict:
        order = self.find(order_id)
        if order["status"] == "cancelled":
            raise ToolError("This order is already cancelled.")
        if order["status"] != "processing":
            raise ToolError(
                f"This order cannot be cancelled. Its status is: {order['status']}."
            )
        return order


def clean_order_id(text: str) -> str:
    """Speech to text may write 1234 as "12 34" or "1-2-3-4"."""
    return "".join(character for character in text if character.isdecimal())


def spell_digits(number: str) -> str:
    """Otherwise the voice says five thousand six hundred seventy-eight."""
    return " ".join(DIGIT_WORDS[int(digit)] for digit in number)


def create_order_tools(order_book: OrderBook) -> list[Tool]:
    order_id = {
        "type": "string",
        "description": (
            "The order number: four digits, for example 1234. Always give the "
            "digits that the user said, even if there are too few or too many."
        ),
    }
    status_tool = Tool(
        name="get_order_status",
        description=(
            "Look up one order: the item, its status and when it arrives. "
            "Use it whenever the user asks about an order. "
            "If you do not know the order number, ask for it first."
        ),
        inputs={"order_id": order_id},
        run=order_book.get_order_status,
    )
    cancel_tool = Tool(
        name="cancel_order",
        description=(
            "Cancel one order. Use it only when the user asks to cancel an order. "
            "If you do not know the order number, ask for it first."
        ),
        inputs={"order_id": order_id},
        run=order_book.cancel_order,
        only_reads=False,
        make_question=order_book.make_cancel_question,
    )
    return [status_tool, cancel_tool]
