import pytest

from server.tools.orders import OrderBook, create_order_status_tool
from server.tools.registry import ToolError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "order_id", ["1234", "12 34", "1-2-3-4", "1, 2, 3, 4.", "#1234", "order 1234"]
)
async def test_an_order_is_found_however_it_is_written(order_id):
    tool = create_order_status_tool(OrderBook())
    assert await tool.run(order_id=order_id) == {
        "order_id": "1234",
        "item": "running shoes",
        "status": "shipped",
        "arrives": "Thursday",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("order_id", ["9999", "123", "12345", "shoes", ""])
async def test_an_unknown_order_is_explained(order_id):
    with pytest.raises(ToolError, match=f"no order with the number {order_id}"):
        await OrderBook().get_order_status(order_id)


@pytest.mark.asyncio
async def test_callers_do_not_share_their_orders():
    first_caller, second_caller = OrderBook(), OrderBook()
    first_caller.orders["1234"]["status"] = "cancelled"
    order = await second_caller.get_order_status("1234")
    assert order["status"] == "shipped"


def test_the_tool_only_reads_and_needs_an_order_number():
    tool = create_order_status_tool(OrderBook())
    assert tool.only_reads
    assert not tool.needs_confirmation
    assert tool.make_input_schema()["required"] == ["order_id"]
