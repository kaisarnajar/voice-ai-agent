import pytest
from test_barge_in import say, say_everything, set_heard_seconds
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from test_idle import (  # noqa: F401
    CHECK_IN,
    CLIP,
    GOODBYE,
    SILENCE,
    call,
    conversation,
    finish_reply,
    get_sentences,
    goodbye,
    wait_long,
)

from server.call.state import State
from server.hearing.flux import TurnChange
from server.hearing.hold import is_hold_request
from server.speaking.canned import LINES
from server.thinking.llm import ToolRequest

TAKE_YOUR_TIME = LINES["take_your_time"]


@pytest.mark.parametrize(
    "text",
    [
        "Hold on.",
        "Okay, hold on a second, please.",
        "Can you hang on?",
        "Just a sec.",
        "Wait a moment.",
        "One moment.",
        "Give me 5 minutes.",
        "Let me think.",
        "I’ll be right back.",
    ],
)
def test_the_user_asks_us_to_wait(text):
    assert is_hold_request(text)


@pytest.mark.parametrize(
    "text",
    [
        "Put a hold on my order.",
        "Hold on, change it to Friday.",
        "Give me a second example.",
        "Set a timer for one minute.",
        "One minute.",
        "Let me see my orders.",
        "Wait.",
        "Yes.",
        "",
    ],
)
def test_a_request_with_these_words_is_not_lost(text):
    assert not is_hold_request(text)


@pytest.fixture
def hold(call, services, monkeypatch):  # noqa: F811
    monkeypatch.setattr("server.call.idle.HOLD_FOR", SILENCE * 6)
    monkeypatch.setattr("server.call.idle.GOODBYE_AFTER", SILENCE)
    services.canned_audio.save(TAKE_YOUR_TIME, CLIP)
    return call


@pytest.mark.asyncio
async def test_the_agent_waits_longer_but_only_once(hold, browser, stand_in):
    await say(hold, "Give me", TurnChange.STARTED)
    await say(hold, "Give me a minute.", TurnChange.PROBABLY_ENDED)
    await say(hold, "Give me a minute.", TurnChange.ENDED)
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [TAKE_YOUR_TIME]
    await finish_reply(hold, browser)
    await wait_long()
    assert get_sentences(browser) == []

    await wait_long()
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]
    await finish_reply(hold, browser)
    await wait_long()
    assert " ".join(get_sentences(browser)) == GOODBYE
    assert stand_in.requests == []
    assert hold.conversation.memory.messages == []


@pytest.mark.asyncio
async def test_a_sound_over_the_line_does_not_end_the_patience(hold, browser):
    await say_everything(hold, "Hold on.")
    await browser.wait_for("turn_done")
    await say_everything(hold, "Mm-hmm.")
    await finish_reply(hold, browser)
    await wait_long()
    assert get_sentences(browser) == []


@pytest.mark.asyncio
async def test_the_next_question_ends_the_patience(hold, browser):
    await say_everything(hold, "Hold on.")
    await finish_reply(hold, browser)
    await say_everything(hold, "What is a comet?")
    await finish_reply(hold, browser)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_a_hold_over_the_goodbye_keeps_the_call_open(
    goodbye,  # noqa: F811
    browser,
    services,
    monkeypatch,
):
    services.canned_audio.save(TAKE_YOUR_TIME, CLIP)
    set_heard_seconds(goodbye, 0.5, monkeypatch)
    browser.messages.clear()
    await say_everything(goodbye, "Hold on.")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [TAKE_YOUR_TIME]
    await finish_reply(goodbye, browser)
    assert goodbye.state is State.LISTENING
    assert goodbye.listener.is_running()


@pytest.mark.asyncio
async def test_a_yes_after_a_hold_repeats_the_question(
    hold,
    browser,
    reply_with,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Done."])
    await say_everything(hold, "Save tea.")
    await finish_reply(hold, browser)
    await say_everything(hold, "Yes, hold on.")
    await finish_reply(hold, browser)
    await say_everything(hold, "Yes.")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [QUESTION]
    assert saved == []

    await finish_reply(hold, browser)
    await say_everything(hold, "Yes.")
    await browser.wait_for("turn_done")
    assert saved == ["tea"]
