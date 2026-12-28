import asyncio

import pytest

from server.agent import APOLOGY
from server.call import turn
from server.speaking.fillers import LOOKUP_LINES, PROGRESS_LINES, WAITING_LINES
from server.speaking.spoken_answer import INTERRUPTED
from server.thinking.llm import ToolCall, ToolRequest, ToolResult, ToolRound
from server.tools.registry import Tool

SEARCH_CALL = ToolCall("call_1", "search_web", {"question": "Is tea popular?"})
WEATHER_CALL = ToolCall("call_2", "get_weather", {"city": "Pune"})
UNKNOWN_CALL = ToolCall("call_3", "make_tea", {})


@pytest.fixture
def short_waits(monkeypatch):
    monkeypatch.setattr(turn, "FIRST_LINE_AFTER", 0.03)
    monkeypatch.setattr(turn, "NEXT_LINE_AFTER", 0.05)


@pytest.fixture
def slow_tools(conversation, monkeypatch):
    """Each lookup takes this many seconds."""

    def use(seconds):
        async def run_all(tool_calls):
            await asyncio.sleep(seconds)
            return [ToolResult("call_1", {"answer": "Yes."})]

        monkeypatch.setattr(conversation.tool_runner, "run_all", run_all)

    return use


@pytest.fixture
def slow_model(stand_in, monkeypatch):
    """Claude waits this many seconds before each piece."""

    def use(seconds, pieces):
        async def stream_reply(request):
            for piece in pieces:
                await asyncio.sleep(seconds)
                yield piece

        monkeypatch.setattr(stand_in, "stream_reply", stream_reply)

    return use


@pytest.mark.parametrize("lines", [LOOKUP_LINES, WAITING_LINES, PROGRESS_LINES])
def test_no_line_can_come_twice_in_a_row(lines):
    assert len(set(lines)) == len(lines) > 1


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
    expected = [LOOKUP_LINES[0], "Yes, it is."] if has_line else ["Yes, it is."]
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
    assert conversation.turn.answer.sentences == [LOOKUP_LINES[0], "Yes, it is."]


@pytest.mark.asyncio
async def test_the_next_question_gets_another_line(ask, conversation, reply_with):
    asks_for_search = ToolRequest("", [SEARCH_CALL])
    reply_with([asks_for_search], ["Yes."], [asks_for_search], ["Yes."])
    await ask()
    await ask()
    assert conversation.turn.answer.sentences == [LOOKUP_LINES[1], "Yes."]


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
    asking = asyncio.create_task(ask())
    await asyncio.wait_for(page.has_sound.wait(), timeout=1)
    assert ("play", LOOKUP_LINES[0].encode()) in page.events

    may_end.set()
    await asking
    assert conversation.memory.messages[1:] == [
        ToolRound(asks_for_search, [ToolResult("call_1", {"answer": "Yes."})]),
        {"role": "assistant", "content": "Yes, it is."},
    ]


@pytest.mark.asyncio
async def test_a_quick_answer_gets_no_line(ask, conversation, short_waits, slow_model):
    slow_model(0.01, ["Yes, it is."])
    await ask()
    assert conversation.turn.answer.sentences == ["Yes, it is."]


@pytest.mark.asyncio
async def test_a_slow_model_gets_a_line(ask, conversation, short_waits, slow_model):
    slow_model(0.05, ["Yes, it is."])
    await ask()
    assert conversation.turn.answer.sentences == [WAITING_LINES[0], "Yes, it is."]
    answer = {"role": "assistant", "content": "Yes, it is."}
    assert conversation.memory.messages[-1] == answer


@pytest.mark.asyncio
async def test_a_long_lookup_gets_progress_lines(
    ask, conversation, short_waits, slow_tools, reply_with
):
    slow_tools(0.12)
    reply_with([ToolRequest("", [SEARCH_CALL])], ["Yes, it is."])
    await ask()
    lines = [LOOKUP_LINES[0], *PROGRESS_LINES[:2]]
    assert conversation.turn.answer.sentences == [*lines, "Yes, it is."]


@pytest.mark.asyncio
async def test_a_long_lookup_after_words_of_the_model(
    ask, conversation, short_waits, slow_tools, reply_with
):
    slow_tools(0.07)
    asks_for_weather = ToolRequest("Good question.", [WEATHER_CALL])
    reply_with(["Good question.", asks_for_weather], ["Yes."])
    await ask()
    sentences = ["Good question.", PROGRESS_LINES[0], "Yes."]
    assert conversation.turn.answer.sentences == sentences


@pytest.mark.asyncio
async def test_no_line_comes_inside_an_answer(
    ask, conversation, short_waits, slow_model
):
    slow_model(0.02, ["One. ", "Two", " is", " a", " long", " one", ". ", "Three."])
    await ask()
    assert conversation.turn.answer.sentences == [
        "One.",
        "Two is a long one.",
        "Three.",
    ]


@pytest.mark.asyncio
async def test_no_answer_after_a_line_gives_an_apology(
    ask, conversation, short_waits, slow_model
):
    slow_model(0.05, [" "])
    await ask()
    assert conversation.turn.answer.sentences == [WAITING_LINES[0], APOLOGY]


@pytest.mark.asyncio
async def test_an_interruption_ends_the_lines(
    ask, conversation, page, short_waits, slow_tools, reply_with
):
    slow_tools(60)
    reply_with([ToolRequest("", [SEARCH_CALL])])
    asking = asyncio.create_task(ask())
    await asyncio.wait_for(page.has_sound.wait(), timeout=1)
    asking.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asking
    sentences = list(conversation.turn.answer.sentences)
    await asyncio.sleep(0.1)
    assert conversation.turn.answer.sentences == sentences
    conversation.interrupt(reply_id=1, heard_seconds=1.0)
    assert conversation.memory.messages[-1]["content"] == INTERRUPTED


@pytest.mark.asyncio
async def test_a_slow_action_after_a_yes_gets_a_line(
    ask, conversation, stand_in, short_waits, slow_model
):
    async def make_tea():
        await asyncio.sleep(0.05)
        return {"status": "done"}

    tool = Tool("make_tea", "", {}, make_tea, make_question=lambda: "Shall I?")
    conversation.tool_runner.registry.tools["make_tea"] = tool
    conversation.tool_runner.confirmation.waiting_call = UNKNOWN_CALL
    stand_in.question = "Yes."
    slow_model(0, ["The tea is ready."])
    await ask()
    sentences = [WAITING_LINES[0], "The tea is ready."]
    assert conversation.turn.answer.sentences == sentences
