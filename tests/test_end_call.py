import asyncio

import pytest
import pytest_asyncio
from test_barge_in import get_types, say, say_everything, set_heard_seconds
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from test_idle import (  # noqa: F401
    SILENCE,
    call,
    conversation,
    finish_reply,
    get_sentences,
    has_ended,
    wait_long,
)

from server.call.state import State
from server.errors import ServiceError
from server.hearing.flux import TurnChange
from server.speaking.canned import LINES
from server.speaking.spoken_answer import INTERRUPTED
from server.thinking.claude import make_messages
from server.thinking.llm import ToolCall, ToolRequest
from server.tools.end_call import STATUS, create_end_call_tool

END = ToolCall("call_9", "end_call", {"reason": "user_said_goodbye"})
TIME = ToolCall("call_8", "get_time", {})
GOODBYE = "Goodbye, take care!"
ENDING = [GOODBYE, ToolRequest(GOODBYE, [END])]


@pytest.fixture(autouse=True)
def short_wait(monkeypatch):
    monkeypatch.setattr("server.call.goodbye.TIME_FOR_LAST_WORDS", SILENCE)


@pytest_asyncio.fixture
async def ending(call, browser, reply_with):  # noqa: F811
    """The agent is saying its goodbye now."""
    reply_with(ENDING, ["Rome."])
    await say_everything(call, "That's all, bye.")
    await browser.wait_for("turn_done")
    return call


def get_results(session):
    """What Claude was told about its tool calls."""
    rounds = [
        m for m in session.conversation.memory.messages if not isinstance(m, dict)
    ]
    return [result.content for tool_round in rounds for result in tool_round.results]


@pytest.mark.asyncio
async def test_nothing_is_said_after_the_goodbye(ending, browser, stand_in):
    assert get_sentences(browser) == [GOODBYE]
    assert not has_ended(browser)
    await finish_reply(ending, browser)
    await wait_long()
    assert get_types(browser) == ["call_ended", "state"]
    assert not ending.listener.is_running()
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_without_words_we_say_the_stored_goodbye(call, browser, reply_with):  # noqa: F811
    reply_with([ToolRequest("", [END])])
    await say_everything(call, "Bye.")
    await browser.wait_for("turn_done")
    assert " ".join(get_sentences(browser)) == LINES["goodbye"]


@pytest.mark.asyncio
async def test_a_new_start_goes_on_with_a_valid_conversation(ending, browser, stand_in):
    await finish_reply(ending, browser)
    await browser.wait_for("call_ended")
    await wait_long()
    browser.messages.clear()
    ending.start()
    await say_everything(ending, "What is the capital of Italy?")
    await finish_reply(ending, browser)
    await wait_long()
    assert not has_ended(browser)

    messages = make_messages(stand_in.requests[1])
    assert [m["role"] for m in messages] == ["user", "assistant"] * 2 + ["user"]
    [tool_use] = messages[1]["content"]
    [result] = messages[2]["content"]
    assert tool_use["id"] == result["tool_use_id"]
    assert messages[3]["content"] == GOODBYE


@pytest.mark.asyncio
async def test_a_question_over_the_goodbye_keeps_the_call_open(
    ending, browser, stand_in, monkeypatch
):
    set_heard_seconds(ending, 0.4, monkeypatch)
    browser.messages.clear()
    await say_everything(ending, "Wait, what is the capital of Italy?")
    await finish_reply(ending, browser)
    await wait_long()
    assert not has_ended(browser)
    assert ending.listener.is_running()
    tool_round, goodbye = stand_in.requests[1][1:3]
    assert tool_round.results[0].content == {"status": STATUS}
    assert goodbye["content"].endswith(INTERRUPTED)


@pytest.mark.asyncio
async def test_a_bye_over_the_goodbye_does_not_stop_it(ending, browser):
    await say_everything(ending, "Bye bye.")
    assert "stop_playback" not in get_types(browser)
    await finish_reply(ending, browser)
    await browser.wait_for("call_ended")


@pytest.mark.asyncio
async def test_a_draft_does_not_end_the_call(call, browser, reply_with):  # noqa: F811
    reply_with(ENDING, ["Rome."])
    await say(call, "Thanks", TurnChange.STARTED)
    await say(call, "Thanks, bye", TurnChange.PROBABLY_ENDED)
    await asyncio.sleep(0.02)
    assert not call.goodbye.is_active
    await say(call, "Thanks, bye", TurnChange.RESUMED)
    await say(call, "Thanks, bye the way, a question.", TurnChange.ENDED)
    await finish_reply(call, browser)
    assert not call.goodbye.is_active


@pytest.mark.asyncio
async def test_the_other_tools_come_first(call, browser, reply_with):  # noqa: F811
    reply_with([ToolRequest("", [TIME, END])], ["It is noon."])
    await say_everything(call, "What time is it? Bye.")
    await finish_reply(call, browser)
    assert call.state is State.LISTENING
    assert not has_ended(browser)
    assert "error" in get_results(call)[1]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("words", "is_refused"), [("Thanks, bye.", True), ("No, bye.", False)]
)
async def test_an_open_question_is_not_forgotten(
    call,  # noqa: F811
    browser,
    reply_with,
    stand_in,
    saved,  # noqa: F811
    words,
    is_refused,
):
    registry = call.conversation.tool_runner.registry
    registry.tools["end_call"] = create_end_call_tool(call.start_ending)
    reply_with([ToolRequest("", [SAVE_TEA])], ENDING, ["Tea is not saved. Save it?"])
    await say_everything(call, "Save tea.")
    await finish_reply(call, browser)
    await say_everything(call, words)
    await browser.wait_for("turn_done")
    assert call.goodbye.is_active is not is_refused
    assert len(stand_in.requests) == (3 if is_refused else 2)
    assert saved == []


@pytest.mark.asyncio
async def test_a_failed_voice_still_ends_the_call(call, browser, reply_with, stand_in):  # noqa: F811
    stand_in.speak_error = ServiceError("The voice is down.")
    reply_with([ToolRequest("", [END])])
    await say_everything(call, "Bye.")
    await browser.wait_for("call_ended")
    assert LINES["error"] not in get_sentences(browser)
    assert call.state is State.LISTENING


@pytest.mark.asyncio
async def test_stop_during_the_goodbye_ends_nothing_later(ending, browser):
    await ending.stop(heard_seconds=0.2)
    ending.start()
    await wait_long()
    assert not has_ended(browser)
    assert ending.listener.is_running()


@pytest.mark.asyncio
async def test_a_reminder_comes_also_after_the_end(ending, browser):
    await ending.timers.start_timer(SILENCE * 4, "tea")
    await finish_reply(ending, browser)
    await browser.wait_for("call_ended")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == ["Time is up: tea."]
