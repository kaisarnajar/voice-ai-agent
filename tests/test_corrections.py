import pytest

from server.thinking.llm import ToolCall, ToolRequest
from server.tools.corrections import STOP_ASKING


@pytest.fixture
def try_order(ask, conversation, reply_with):
    """Asks one question about these order numbers, and returns the results."""

    async def run(*order_ids, tool_name="get_order_status"):
        calls = [
            ToolCall(f"call_{order_id}", tool_name, {"order_id": order_id})
            for order_id in order_ids
        ]
        reply_with([ToolRequest("", calls)], ["All right."])
        await ask()
        return conversation.turn.tool_rounds[0].results

    return run


def must_stop(result):
    return STOP_ASKING in result.content["error"]


@pytest.mark.asyncio
async def test_after_three_wrong_numbers_we_stop_asking(try_order):
    tries = [(await try_order(number))[0] for number in ("123", "1239", "1238", "1")]
    assert [must_stop(result) for result in tries] == [False, False, True, True]
    assert tries[2].content["error"].startswith("There is no order with the number")


@pytest.mark.asyncio
async def test_a_right_number_starts_the_count_again(try_order):
    await try_order("1111")
    await try_order("2222")
    [found] = await try_order("1234")
    assert not found.is_error
    [wrong] = await try_order("3333")
    assert not must_stop(wrong)


@pytest.mark.asyncio
async def test_three_wrong_numbers_at_once_are_one_try(try_order):
    results = await try_order("1111", "2222", "3333")
    assert not any(must_stop(result) for result in results)


@pytest.mark.asyncio
async def test_both_order_tools_share_the_count(try_order):
    await try_order("1111", tool_name="cancel_order")
    await try_order("2222")
    [wrong] = await try_order("3333", tool_name="cancel_order")
    assert must_stop(wrong)


@pytest.mark.asyncio
async def test_an_order_that_cannot_be_cancelled_is_not_a_wrong_number(try_order):
    for _ in range(4):
        [result] = await try_order("1234", tool_name="cancel_order")
        assert result.is_error
        assert not must_stop(result)


@pytest.mark.asyncio
async def test_another_topic_has_its_own_count(try_order, conversation):
    for _ in range(3):
        await try_order("1111")
    corrections = conversation.tool_runner.corrections
    assert corrections.must_stop("order_id")
    assert not corrections.must_stop("city")
