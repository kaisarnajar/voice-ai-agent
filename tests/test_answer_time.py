import asyncio

import pytest

from server.thinking.llm import ToolCall, ToolRequest, ToolResult

SEARCH = ToolRequest("", [ToolCall("call_1", "search_web", {"question": "Tea?"})])
WEATHER = ToolRequest("", [ToolCall("call_2", "get_weather", {"city": "Pune"})])
LOOKUP_MS = 60


@pytest.fixture(autouse=True)
def slow_lookups(conversation, monkeypatch):
    async def run_all(tool_calls):
        await asyncio.sleep(LOOKUP_MS / 1000)
        return [ToolResult(call.call_id, {"answer": "Yes."}) for call in tool_calls]

    monkeypatch.setattr(conversation.tool_runner, "run_all", run_all)


def get_wait(trace):
    """Between the first line and the answer."""
    return trace.marks["answer_audio"] - trace.marks["first_audio"]


@pytest.mark.asyncio
async def test_a_simple_answer_has_only_one_time(ask, page):
    trace = await ask()
    assert "answer_audio" not in trace.marks
    assert page.answer_marks is None


@pytest.mark.asyncio
async def test_a_quick_lookup_has_only_one_time(ask, reply_with):
    reply_with([WEATHER], ["It is clear."])
    assert "answer_audio" not in (await ask()).marks


@pytest.mark.asyncio
async def test_a_line_before_the_answer_gives_two_times(ask, page, reply_with):
    reply_with([SEARCH], ["Yes. ", "It is."])
    trace = await ask()
    assert get_wait(trace) >= LOOKUP_MS - 5
    assert "answer_audio" not in page.marks  # not known at the first sound
    assert page.answer_marks["answer_audio"] == trace.marks["answer_audio"]
    assert "tts_done" not in page.answer_marks  # the page has it early


@pytest.mark.asyncio
async def test_words_of_the_model_before_a_tool_are_not_the_answer(ask, reply_with):
    reply_with(["Good question. ", WEATHER], ["Yes."])
    assert get_wait(await ask()) >= LOOKUP_MS - 5


@pytest.mark.asyncio
async def test_only_the_last_part_is_the_answer(ask, reply_with):
    reply_with([SEARCH], ["Let me also check the weather. ", WEATHER], ["Yes."])
    assert get_wait(await ask()) >= 2 * LOOKUP_MS - 5


@pytest.mark.asyncio
async def test_the_answer_waits_until_the_line_has_ended(ask, page, reply_with):
    page.seconds_left = 1.0
    reply_with([SEARCH], ["Yes."])
    assert get_wait(await ask()) >= LOOKUP_MS + 995
