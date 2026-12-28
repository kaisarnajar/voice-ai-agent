import asyncio

import pytest

from server.call.turn import NOT_STARTED
from server.thinking.llm import ToolCall, ToolRequest, ToolResult
from server.tools.registry import Tool, ToolRegistry
from server.tools.runner import STILL_RUNNING

LOOK = ToolCall("call_1", "look", {})
BREW = ToolCall("call_2", "brew", {})
POUR = ToolCall("call_3", "pour", {})
SELL = ToolCall("call_4", "sell", {})  # this one needs a yes


class Kitchen:
    """Every tool waits until the test lets it end."""

    def __init__(self):
        self.started = []
        self.done = []
        self.has_started = asyncio.Event()
        self.may_end = asyncio.Event()

    def make_tool(self, name, **settings):
        async def run():
            self.started.append(name)
            self.has_started.set()
            await self.may_end.wait()
            self.done.append(name)
            return {"status": "done"}

        return Tool(name, "", {}, run, **settings)


@pytest.fixture
def kitchen(conversation):
    kitchen = Kitchen()
    tools = [
        kitchen.make_tool("look"),
        kitchen.make_tool("brew", only_reads=False),
        kitchen.make_tool("pour", only_reads=False),
        kitchen.make_tool("sell", only_reads=False, make_question=lambda: "Sell?"),
    ]
    conversation.tool_runner.registry = ToolRegistry(tools)
    return kitchen


@pytest.fixture
def interrupt_during(ask, conversation, kitchen, reply_with):
    async def run(*calls):
        reply_with([ToolRequest("", list(calls))], ["Later."])
        asking = asyncio.create_task(ask())
        await asyncio.wait_for(kitchen.has_started.wait(), timeout=1)
        asking.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asking
        conversation.interrupt(reply_id=1, heard_seconds=0.0)

    return run


def get_results(conversation):
    """What the memory says about the newest actions."""
    return [result.content for result in conversation.memory.messages[1].results]


@pytest.mark.asyncio
async def test_a_started_action_finishes_and_is_remembered(
    interrupt_during, conversation, kitchen
):
    await interrupt_during(BREW)
    assert get_results(conversation) == [STILL_RUNNING]

    kitchen.may_end.set()
    await asyncio.sleep(0.01)
    assert kitchen.done == ["brew"]
    assert get_results(conversation) == [{"status": "done"}]
    assert conversation.tool_runner.actions == set()


@pytest.mark.asyncio
async def test_the_next_question_sees_the_result(
    interrupt_during, ask, conversation, stand_in, kitchen
):
    await interrupt_during(BREW)
    kitchen.may_end.set()
    await ask()
    tool_round = stand_in.requests[-1][1]
    assert tool_round.results == [ToolResult("call_2", {"status": "done"})]


@pytest.mark.asyncio
async def test_an_action_that_has_not_started_never_starts(
    interrupt_during, conversation, kitchen
):
    await interrupt_during(BREW, POUR)
    kitchen.may_end.set()
    await asyncio.sleep(0.01)
    assert kitchen.started == ["brew"]
    assert get_results(conversation) == [{"status": "done"}, NOT_STARTED]


@pytest.mark.asyncio
async def test_a_lookup_is_dropped(interrupt_during, conversation, kitchen):
    await interrupt_during(LOOK)
    kitchen.may_end.set()
    await asyncio.sleep(0.01)
    assert kitchen.done == []
    assert len(conversation.memory.messages) == 2  # the question and the interruption


@pytest.mark.asyncio
async def test_a_confirmed_action_finishes_too(
    ask, conversation, stand_in, kitchen, reply_with
):
    reply_with([ToolRequest("", [SELL])])
    await ask()
    assert kitchen.started == []

    stand_in.question = "Yes."
    asking = asyncio.create_task(ask())
    await asyncio.wait_for(kitchen.has_started.wait(), timeout=1)
    asking.cancel()
    conversation.interrupt(reply_id=2, heard_seconds=0.0)
    assert conversation.memory.messages[-2].results[0].content == STILL_RUNNING

    kitchen.may_end.set()
    await asyncio.sleep(0.01)
    assert conversation.memory.messages[-2].results[0].content == {"status": "done"}


@pytest.mark.asyncio
async def test_a_question_stopped_by_an_interruption_waits_for_no_yes(
    ask, conversation, kitchen, reply_with
):
    reply_with([ToolRequest("", [SELL])])
    asking = asyncio.create_task(ask())
    while conversation.tool_runner.confirmation.waiting_call is None:
        await asyncio.sleep(0)
    asking.cancel()
    conversation.interrupt(reply_id=1, heard_seconds=0.0)
    await asyncio.sleep(0.01)
    assert conversation.tool_runner.confirmation.waiting_call is None


@pytest.mark.asyncio
async def test_no_action_survives_the_call(interrupt_during, conversation, kitchen):
    await interrupt_during(BREW)
    await conversation.tool_runner.close()
    kitchen.may_end.set()
    await asyncio.sleep(0.01)
    assert kitchen.done == []


@pytest.mark.asyncio
async def test_leaving_the_page_ends_the_actions(session, kitchen):
    never = asyncio.create_task(asyncio.sleep(60))
    session.conversation.tool_runner.actions.add(never)
    await session.close()
    assert never.cancelled()
