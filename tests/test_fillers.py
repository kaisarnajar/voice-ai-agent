import asyncio
from itertools import pairwise

import pytest

from server.fillers import LINES, Fillers
from server.llm import ToolCall, ToolRequest, ToolResult, ToolRound

SEARCH_CALL = ToolCall("call_1", "search_web", {"question": "Is tea popular?"})
WEATHER_CALL = ToolCall("call_2", "get_weather", {"city": "Pune"})
UNKNOWN_CALL = ToolCall("call_3", "make_tea", {})


def test_the_same_line_never_comes_twice_in_a_row():
    fillers = Fillers()
    lines = [fillers.get_next() for _ in range(3 * len(LINES))]
    assert set(lines) == set(LINES)
    for line, next_line in pairwise(lines):
        assert line != next_line


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("calls", "has_line"),
    [
        ([SEARCH_CALL], True),
        ([WEATHER_CALL, SEARCH_CALL], True),
        ([WEATHER_CALL], False),
        ([UNKNOWN_CALL], False),
    ],
)
async def test_only_a_slow_tool_gets_a_line(
    ask, conversation, reply_with, calls, has_line
):
    reply_with([ToolRequest("", calls)], ["Yes, it is."])
    await ask()
    expected = [LINES[0], "Yes, it is."] if has_line else ["Yes, it is."]
    assert conversation.turn.answer.sentences == expected


@pytest.mark.asyncio
async def test_the_model_has_said_something_already(ask, conversation, reply_with):
    asks_for_search = ToolRequest("Good question.", [SEARCH_CALL])
    reply_with(["Good question.", asks_for_search], ["Yes, it is."])
    await ask()
    assert conversation.turn.answer.sentences == ["Good question.", "Yes, it is."]


@pytest.mark.asyncio
async def test_two_lookups_get_one_line(ask, conversation, reply_with):
    asks_for_search = ToolRequest("", [SEARCH_CALL])
    reply_with([asks_for_search], [asks_for_search], ["Yes, it is."])
    await ask()
    assert conversation.turn.answer.sentences == [LINES[0], "Yes, it is."]


@pytest.mark.asyncio
async def test_the_next_question_gets_another_line(ask, conversation, reply_with):
    asks_for_search = ToolRequest("", [SEARCH_CALL])
    reply_with([asks_for_search], ["Yes."], [asks_for_search], ["Yes."])
    await ask()
    await ask()
    assert conversation.turn.answer.sentences == [LINES[1], "Yes."]


@pytest.mark.asyncio
async def test_the_line_is_heard_during_the_lookup_and_not_remembered(
    ask, conversation, page, reply_with, monkeypatch
):
    may_end = asyncio.Event()

    async def search_slowly(tool_calls):
        await may_end.wait()
        return [ToolResult("call_1", {"answer": "Yes."})]

    monkeypatch.setattr(conversation.tool_runner, "run_all", search_slowly)
    asks_for_search = ToolRequest("", [SEARCH_CALL])
    reply_with([asks_for_search], ["Yes, it is."])
    turn = asyncio.create_task(ask())
    await asyncio.wait_for(page.has_sound.wait(), timeout=1)
    assert ("play", LINES[0].encode()) in page.events

    may_end.set()
    await turn
    assert conversation.memory.messages[1:] == [
        ToolRound(asks_for_search, [ToolResult("call_1", {"answer": "Yes."})]),
        {"role": "assistant", "content": "Yes, it is."},
    ]
