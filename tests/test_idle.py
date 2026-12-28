import asyncio

import pytest
import pytest_asyncio
from test_barge_in import get_types, say, say_everything, set_heard_seconds
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from traces import read_traces

from server.audio import TTS_BYTES_PER_SECOND
from server.canned import LINES
from server.flux import TurnChange
from server.idle import is_only_present
from server.llm import ToolRequest
from server.state import State

CHECK_IN = LINES["check_in"]
CLIP = b"\1\2" * (TTS_BYTES_PER_SECOND // 2)  # 1 second
SILENCE = 0.05


@pytest.fixture
def conversation(session):
    """So that the fixture "saved" gives its tool to this call."""
    return session.conversation


@pytest_asyncio.fixture
async def call(session, services, monkeypatch):
    """It is running, nobody talks, and the check-in comes very soon."""
    monkeypatch.setattr("server.idle.CHECK_IN_AFTER", SILENCE)
    monkeypatch.setattr("server.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    services.canned_audio.save(CHECK_IN, CLIP)
    session.start()
    yield session
    await session.close()


async def wait_long():
    await asyncio.sleep(SILENCE * 3)


async def finish_reply(session, browser):
    await browser.wait_for("turn_done")
    browser.messages.clear()
    await session.finish_playback(session.reply_id)


def get_sentences(browser):
    return [m["text"] for m in browser.messages if m["type"] == "sentence"]


@pytest.mark.asyncio
async def test_there_is_one_check_in_for_one_silence(call, browser, stand_in):
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]
    assert browser.sounds == [(1).to_bytes(4, "big") + CLIP]
    assert stand_in.requests == []

    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == []
    assert call.state is State.LISTENING
    assert call.conversation.memory.messages == []
    await call.close()
    [trace] = read_traces()
    assert trace["status"] == "done"
    assert "end_noticed" not in trace["marks"]


@pytest.mark.asyncio
async def test_the_clock_waits_for_the_end_of_the_sound(call, browser):
    await say_everything(call, "Hello.")
    await browser.wait_for("turn_done")
    await wait_long()
    assert CHECK_IN not in get_sentences(browser)

    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_the_clock_stands_still_while_the_user_speaks(call, browser):
    await say(call, "I think", TurnChange.STARTED)
    await wait_long()
    assert get_sentences(browser) == []
    await say(call, "", TurnChange.ENDED)  # nothing to answer
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_a_yes_over_the_check_in_is_answered(
    call, browser, stand_in, monkeypatch
):
    await wait_long()
    set_heard_seconds(call, 0.5, monkeypatch)
    browser.messages.clear()
    await say_everything(call, "Yes.")
    await browser.wait_for("turn_done")
    assert "stop_playback" in get_types(browser)
    assert stand_in.requests == [[{"role": "user", "content": "Yes."}]]

    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]  # a new silence


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("heard", "sentences"), [("Mm-hmm.", [CHECK_IN]), (CHECK_IN, [])]
)
async def test_a_sound_of_the_user_counts_but_an_echo_does_not(
    call, browser, monkeypatch, heard, sentences
):
    await wait_long()
    set_heard_seconds(call, 0.9, monkeypatch)
    await say_everything(call, heard)
    assert call.state is State.AGENT_TURN
    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == sentences


@pytest.mark.asyncio
@pytest.mark.parametrize("is_over_check_in", [True, False])
@pytest.mark.parametrize("answer", ["Yes.", "I'm here.", "Yes, save it."])
async def test_a_yes_to_the_check_in_approves_nothing(
    call,
    browser,
    reply_with,
    monkeypatch,
    saved,  # noqa: F811
    is_over_check_in,
    answer,
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Done."])
    await say_everything(call, "Save tea.")
    await finish_reply(call, browser)
    await wait_long()
    if is_over_check_in:
        set_heard_seconds(call, 0.5, monkeypatch)
    else:
        await finish_reply(call, browser)
    browser.messages.clear()

    await say_everything(call, answer)
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [QUESTION]
    assert saved == []

    await finish_reply(call, browser)
    await say_everything(call, "Yes.")
    await browser.wait_for("turn_done")
    assert saved == ["tea"]


@pytest.mark.asyncio
async def test_a_second_yes_over_the_repeated_question_approves_nothing(
    call,
    browser,
    reply_with,
    monkeypatch,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])])
    await say_everything(call, "Save tea.")
    await finish_reply(call, browser)
    await wait_long()
    set_heard_seconds(call, 0.5, monkeypatch)
    for answer in ["Yes.", "Yes.", "I'm still here."]:
        browser.messages.clear()
        await say_everything(call, answer)
        await browser.wait_for("turn_done")
        assert get_sentences(browser) == [QUESTION]
    assert saved == []


@pytest.mark.asyncio
async def test_nobody_is_asked_while_a_timer_runs(call, browser):
    await call.timers.start_timer(60, "tea")
    await say_everything(call, "Thanks.")
    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == []


@pytest.mark.asyncio
async def test_a_reminder_waits_for_the_check_in(call, browser):
    await wait_long()
    await call.announce("Time is up: tea.")
    assert get_sentences(browser) == [CHECK_IN]
    await finish_reply(call, browser)
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == ["Time is up: tea."]


@pytest.mark.asyncio
async def test_after_stop_the_clock_does_not_run(call, browser):
    await call.stop(heard_seconds=0)
    await call.announce("Time is up: tea.")
    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == []

    call.start()
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_no_task_is_left_after_the_call(call):
    await call.close()
    assert call.idle_clock.task.done()


@pytest.mark.parametrize(
    ("text", "is_present"),
    [
        ("Yes, I’m still here.", True),
        ("Yeah.", True),
        ("Here is my question.", False),
        ("No.", False),
        ("", False),
    ],
)
def test_some_words_only_say_that_the_user_is_there(text, is_present):
    assert is_only_present(text) is is_present
