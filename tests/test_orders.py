import pytest

from server.thinking.llm import ToolCall, ToolRequest
from server.tools.orders import OrderBook, create_order_tools
from server.tools.registry import ToolError, WrongInputError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "order_id", ["1234", "12 34", "1-2-3-4", "1, 2, 3, 4.", "#1234", "order 1234"]
)
async def test_an_order_is_found_however_it_is_written(order_id):
    assert await OrderBook().get_order_status(order_id) == {
        "order_id": "1234",
        "item": "running shoes",
        "status": "shipped",
        "arrives": "Thursday",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("order_id", "problem"),
    [
        ("9999", "There is no order with the number 9999."),
        ("1 2 3", "An order number has 4 digits, but we heard 3: 123."),
        ("12345", "An order number has 4 digits, but we heard 5: 12345."),
        ("shoes", "An order number has 4 digits, but we heard 0: none."),
    ],
)
async def test_a_wrong_number_is_explained(order_id, problem):
    with pytest.raises(WrongInputError) as error:
        await OrderBook().get_order_status(order_id)
    assert str(error.value) == problem


@pytest.mark.asyncio
async def test_callers_do_not_share_their_orders():
    first_caller, second_caller = OrderBook(), OrderBook()
    await first_caller.cancel_order("5678")
    order = await second_caller.get_order_status("5678")
    assert order["status"] == "processing"


def test_only_cancelling_needs_a_yes():
    status_tool, cancel_tool = create_order_tools(OrderBook())
    assert status_tool.only_reads
    assert status_tool.make_question is None
    assert not cancel_tool.only_reads
    question = cancel_tool.make_question(order_id="56 78")
    assert question == "Shall I cancel order five six seven eight, the coffee maker?"


@pytest.mark.asyncio
async def test_a_cancelled_order_stays_cancelled():
    order_book = OrderBook()
    cancelled = {"order_id": "5678", "item": "coffee maker", "status": "cancelled"}
    assert await order_book.cancel_order("5678") == cancelled
    with pytest.raises(ToolError, match="already cancelled"):
        await order_book.cancel_order("5678")
    assert await order_book.get_order_status("5678") == cancelled


@pytest.mark.parametrize(
    ("order_id", "problem"),
    [("1234", "cannot be cancelled. Its status is: shipped"), ("9999", "no order")],
)
def test_there_is_no_question_when_it_is_impossible(order_id, problem):
    with pytest.raises(ToolError, match=problem):
        OrderBook().make_cancel_question(order_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("user_answer", "status"),
    [
        ("Yes, please.", "cancelled"),
        ("Yes, cancel it.", "cancelled"),
        ("Yes, cancel the order.", "cancelled"),
        ("Cancel.", "processing"),
        ("No.", "processing"),
        ("Yes, but later.", "processing"),
    ],
)
async def test_the_user_decides(
    ask, conversation, stand_in, reply_with, user_answer, status
):
    asks_to_cancel = ToolRequest(
        "", [ToolCall("call_1", "cancel_order", {"order_id": "5678"})]
    )
    reply_with([asks_to_cancel], ["All right."])
    await ask()
    question = "Shall I cancel order five six seven eight, the coffee maker?"
    assert conversation.turn.answer.sentences == [question]

    stand_in.question = user_answer
    await ask()
    status_tool = conversation.tool_runner.registry.find("get_order_status")
    assert (await status_tool.run(order_id="5678"))["status"] == status
