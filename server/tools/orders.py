from server.tools.registry import Tool, ToolError

# Sample data, until we have a database.
SAMPLE_ORDERS = {
    "1234": {"item": "running shoes", "status": "shipped", "arrives": "Thursday"},
    "5678": {
        "item": "coffee maker",
        "status": "processing",
        "arrives": "next Monday",
    },
}


class OrderBook:
    """Each call has its own one, so callers never see each other's changes."""

    def __init__(self):
        self.orders = {
            order_id: dict(order) for order_id, order in SAMPLE_ORDERS.items()
        }

    async def get_order_status(self, order_id: str) -> dict:
        clean_id = clean_order_id(order_id)
        order = self.orders.get(clean_id)
        if order is None:
            raise ToolError(f"There is no order with the number {order_id}.")
        return {"order_id": clean_id, **order}


def clean_order_id(text: str) -> str:
    """Speech to text may write 1234 as "12 34" or "1-2-3-4"."""
    return "".join(character for character in text if character.isdecimal())


def create_order_status_tool(order_book: OrderBook) -> Tool:
    return Tool(
        name="get_order_status",
        description=(
            "Look up one order: the item, its status and when it arrives. "
            "Use it whenever the user asks about an order. "
            "If you do not know the order number, ask for it first."
        ),
        inputs={
            "order_id": {
                "type": "string",
                "description": "The order number: four digits, for example 1234",
            }
        },
        run=order_book.get_order_status,
    )
