import asyncio

import pytest

from server.llm import ToolCall, ToolRequest, ToolResult, ToolRound
from server.prompts import ANSWER_NOW
from server.spoken_answer import INTERRUPTED

QUESTION = {"role": "user", "content": "Hello?"}
WEATHER_CALL = ToolCall("call_1", "get_weather", {"city": "Pune"})
ORDER_CALL = ToolCall("call_2", "get_order_status", {"order_id": "12 34"})
WEATHER = ToolResult("call_1", {"city": "Pune", "sky": "clear sky"})
ORDER = ToolResult(
    "call_2",
    {
        "order_id": "1234",
        "item": "running shoes",
        "status": "shipped",
        "arrives": "Thursday",
    },
)


def agent(text):
    return {"role": "assistant", "content": text}


@pytest.fixture
def reply_with(stand_in, monkeypatch):
    """Each list is one answer of the language model."""

    def use(*replies):
        remaining = list(replies)

        async def stream_reply(request):
            stand_in.requests.append(request.messages)
            for piece in remaining.pop(0):
                yield piece

        monkeypatch.setattr(stand_in, "stream_reply", stream_reply)

    return use


@pytest.mark.asyncio
async def test_the_answer_uses_the_result_of_the_tool(
    ask, conversation, page, stand_in, reply_with
):
    asks_for_weather = ToolRequest("", [WEATHER_CALL], original="as Claude sent it")
    reply_with([asks_for_weather], ["It is clear."])
    await ask()

    assert stand_in.requests == [
        [QUESTION],
        [QUESTION, ToolRound(asks_for_weather, [WEATHER])],
    ]
    assert conversation.memory.messages == [
        QUESTION,
        ToolRound(ToolRequest("", [WEATHER_CALL]), [WEATHER]),
        agent("It is clear."),
    ]
    assert [event for event in page.events if event[0] == "play"] == [
        ("play", b"It is clear.")
    ]


@pytest.mark.asyncio
async def test_text_before_a_tool_is_spoken_but_remembered_once(
    ask, conversation, reply_with
):
    asks_for_weather = ToolRequest("Let me check.", [WEATHER_CALL])
    reply_with(["Let me check.", asks_for_weather], ["It is clear."])
    await ask()

    assert conversation.turn.answer.sentences == ["Let me check.", "It is clear."]
    assert conversation.memory.messages == [
        QUESTION,
        ToolRound(asks_for_weather, [WEATHER]),
        agent("It is clear."),
    ]


@pytest.mark.asyncio
async def test_two_tools_in_one_request(ask, conversation, reply_with):
    asks_for_both = ToolRequest("", [WEATHER_CALL, ORDER_CALL])
    reply_with([asks_for_both], ["Clear, and shipped."])
    await ask()
    assert conversation.memory.messages[1] == ToolRound(asks_for_both, [WEATHER, ORDER])


@pytest.mark.asyncio
async def test_every_round_is_remembered_in_the_next_question(
    ask, stand_in, reply_with
):
    asks_for_weather = ToolRequest("", [WEATHER_CALL])
    asks_for_order = ToolRequest("", [ORDER_CALL])
    reply_with([asks_for_weather], [asks_for_order], ["Done."], ["Thursday."])
    await ask()
    await ask()
    assert stand_in.requests[-1] == [
        QUESTION,
        ToolRound(asks_for_weather, [WEATHER]),
        ToolRound(asks_for_order, [ORDER]),
        agent("Done."),
        QUESTION,
    ]


@pytest.mark.asyncio
async def test_no_words_after_a_tool_gives_an_apology(ask, conversation, reply_with):
    reply_with(["Let me check.", ToolRequest("Let me check.", [WEATHER_CALL])], [])
    await ask()
    assert conversation.memory.messages[-1]["content"].startswith("Sorry")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("heard_seconds", "answer"),
    [
        (0.5, INTERRUPTED),  # still in "Let me check."
        (1.5, f"It is… {INTERRUPTED}"),
        (2.0, "It is very clear."),
    ],
)
async def test_only_the_heard_part_after_the_tool_is_kept(
    ask, conversation, reply_with, heard_seconds, answer
):
    asks_for_weather = ToolRequest("Let me check.", [WEATHER_CALL])
    reply_with(["Let me check.", asks_for_weather], ["It is very clear."])
    await ask()
    conversation.interrupt(reply_id=1, heard_seconds=heard_seconds)
    assert conversation.memory.messages == [
        QUESTION,
        ToolRound(asks_for_weather, [WEATHER]),
        agent(answer),
    ]


@pytest.mark.asyncio
async def test_an_interruption_during_a_tool_leaves_no_half_round(
    ask, conversation, services, reply_with, monkeypatch
):
    has_started = asyncio.Event()

    async def wait_forever(tool_calls):
        has_started.set()
        await asyncio.sleep(60)

    monkeypatch.setattr(conversation.tool_runner, "run_all", wait_forever)
    reply_with([ToolRequest("", [WEATHER_CALL])])
    turn = asyncio.create_task(ask())
    await has_started.wait()
    turn.cancel()
    with pytest.raises(asyncio.CancelledError):
        await turn
    conversation.interrupt(reply_id=1, heard_seconds=0)
    assert conversation.memory.messages == [QUESTION, agent(INTERRUPTED)]


@pytest.mark.asyncio
async def test_the_language_model_knows_the_tools(ask, stand_in, monkeypatch):
    tool_names = []

    async def stream_reply(request):
        tool_names.extend(tool.name for tool in request.tools)
        yield "Hi."

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    await ask()
    assert tool_names == ["get_weather", "get_order_status"]


@pytest.fixture
def always_ask_for_tools(stand_in, monkeypatch):
    could_use_tools = []

    async def stream_reply(request):
        stand_in.requests.append(request.messages)
        could_use_tools.append(request.can_use_tools)
        if not request.can_use_tools:
            yield "This is all I found."
        yield ToolRequest("", [WEATHER_CALL])

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)
    return could_use_tools


@pytest.mark.asyncio
async def test_after_three_rounds_the_model_must_answer(
    ask, conversation, stand_in, always_ask_for_tools
):
    await asyncio.wait_for(ask(), timeout=1)
    assert always_ask_for_tools == [True, True, True, False]
    assert len(conversation.turn.tool_rounds) == 3
    assert conversation.memory.messages[-1] == agent("This is all I found.")

    answer_now = {"role": "user", "content": ANSWER_NOW}
    assert stand_in.requests[-1][-1] == answer_now
    assert answer_now not in conversation.memory.messages


@pytest.mark.asyncio
async def test_the_next_question_can_use_tools_again(ask, always_ask_for_tools):
    await ask()
    await ask()
    assert always_ask_for_tools == [True, True, True, False] * 2
