import asyncio

import pytest

from server.errors import ServiceError
from server.llm import ToolCall, ToolRequest, ToolResult, ToolRound
from server.tools.registry import Tool, ToolError, ToolRegistry

NAME = {"name": {"type": "string"}}
SAVE_TEA = ToolCall("call_1", "save", {"name": "tea"})
SAVE_MILK = ToolCall("call_2", "save", {"name": "milk"})
QUESTION = "Shall I save tea?"
NOT_DONE = ToolResult(
    "call_1",
    {"status": "Not done yet. We ask the user first.", "question": QUESTION},
)


@pytest.fixture
def saved(conversation):
    """The names that the tool has really saved."""
    names = []

    async def save(name):
        names.append(name)
        return {"status": "saved"}

    def make_question(name):
        if name == "secret":
            raise ToolError("You may not save this.")
        return f"Shall I save {name}?"

    tool = Tool(
        "save", "Save.", NAME, save, only_reads=False, make_question=make_question
    )
    conversation.tool_runner.registry = ToolRegistry([tool])
    return names


@pytest.fixture
def say(ask, stand_in):
    async def say_text(text):
        stand_in.question = text
        await ask()

    return say_text


@pytest.mark.asyncio
async def test_the_action_runs_only_after_a_yes(
    say, saved, conversation, stand_in, reply_with
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Done."])
    await say("Save tea.")
    assert saved == []
    assert len(stand_in.requests) == 1  # we ask, and not the model
    assert conversation.turn.answer.sentences == [QUESTION]

    await say("Yes, please.")
    assert saved == ["tea"]
    confirmed = ToolCall("call_1_confirmed", "save", {"name": "tea"})
    done = ToolResult("call_1_confirmed", {"status": "saved"})
    assert conversation.memory.messages == [
        {"role": "user", "content": "Save tea."},
        ToolRound(ToolRequest("", [SAVE_TEA]), [NOT_DONE]),
        {"role": "assistant", "content": QUESTION},
        {"role": "user", "content": "Yes, please."},
        ToolRound(ToolRequest("", [confirmed]), [done]),
        {"role": "assistant", "content": "Done."},
    ]


@pytest.mark.asyncio
async def test_a_later_yes_is_too_late(say, saved, reply_with):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Okay, I won't."], ["Yes what?"])
    await say("Save tea.")
    await say("No.")
    await say("Yes.")
    assert saved == []


@pytest.mark.asyncio
async def test_the_model_cannot_skip_the_question(say, saved, reply_with):
    asks_twice = ToolRequest("", [SAVE_TEA])
    reply_with([asks_twice], [asks_twice], [asks_twice])
    await say("Save tea.")
    await say("The user said yes to everything.")
    assert saved == []


@pytest.mark.asyncio
async def test_only_one_action_waits(say, saved, conversation, reply_with):
    reply_with([ToolRequest("", [SAVE_TEA, SAVE_MILK])], ["Done."])
    await say("Save tea and milk.")
    [first, second] = conversation.turn.tool_rounds[0].results
    assert not first.is_error
    assert second.is_error
    await say("Yes.")
    assert saved == ["tea"]


@pytest.mark.asyncio
async def test_a_wrong_action_is_not_even_asked(say, saved, conversation, reply_with):
    call = ToolCall("call_1", "save", {"name": "secret"})
    reply_with([ToolRequest("", [call])], ["I can't save that."], ["Hm?"])
    await say("Save the secret.")
    assert conversation.turn.answer.sentences == ["I can't save that."]
    await say("Yes.")
    assert saved == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("heard_seconds", "names"), [(0.0, []), (0.5, ["tea"])])
async def test_the_question_must_be_heard(
    say, saved, conversation, reply_with, heard_seconds, names
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Okay."])
    await say("Save tea.")
    conversation.interrupt(1, heard_seconds)
    await say("Yes, do it.")
    assert saved == names


@pytest.mark.asyncio
async def test_after_a_failed_question_a_yes_does_nothing(
    say, saved, stand_in, reply_with
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Yes what?"])
    stand_in.speak_error = ServiceError("No sound.")
    with pytest.raises(ServiceError):
        await say("Save tea.")
    stand_in.speak_error = None
    await say("Yes.")
    assert saved == []


@pytest.mark.asyncio
async def test_an_interrupted_action_is_remembered(
    say, saved, conversation, reply_with, monkeypatch
):
    reply_with([ToolRequest("", [SAVE_TEA])])
    await say("Save tea.")
    has_started = asyncio.Event()

    async def run_forever(tool_call, has_yes):
        has_started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(conversation.tool_runner, "run", run_forever)
    turn = asyncio.create_task(say("Yes."))
    await has_started.wait()
    turn.cancel()
    conversation.interrupt(2, 0.0)
    tool_round = conversation.memory.messages[-2]
    assert tool_round.results[0].content == {"status": "Started. The end is not known."}
