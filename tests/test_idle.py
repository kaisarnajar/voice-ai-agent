import asyncio

import pytest
import pytest_asyncio
from test_barge_in import get_types, say, say_everything, set_heard_seconds
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from traces import read_traces

from server.audio import TTS_BYTES_PER_SECOND
from server.call.idle import is_only_present
from server.call.state import State
from server.errors import ServiceError
from server.hearing.flux import TurnChange
from server.speaking.canned import LINES
from server.thinking.llm import ToolRequest

CHECK_IN = LINES["check_in"]
GOODBYE = LINES["goodbye"]
CLIP = b"\1\2" * (TTS_BYTES_PER_SECOND // 2)  # 1 second
SILENCE = 0.05


@pytest.fixture
def conversation(session):
    """So that the fixture "saved" gives its tool to this call."""
    return session.conversation


@pytest_asyncio.fixture
async def call(session, services, monkeypatch):
    """It is running, nobody talks, and the check-in comes very soon."""
    monkeypatch.setattr("server.call.idle.CHECK_IN_AFTER", SILENCE)
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    services.canned_audio.save(CHECK_IN, CLIP)
    session.start()
    yield session
    await session.close()


async def wait_long():
    await asyncio.sleep(SILENCE * 3)


async def say_goodbye(session, browser, monkeypatch, clip=CLIP):
    """The user says nothing after the check-in."""
    monkeypatch.setattr("server.call.idle.GOODBYE_AFTER", SILENCE)
    monkeypatch.setattr("server.call.session.TIME_FOR_LAST_WORDS", SILENCE)
    if clip:
        session.conversation.services.canned_audio.save(GOODBYE, clip)
    await wait_long()
    await finish_reply(session, browser)
    await wait_long()
    assert " ".join(get_sentences(browser)) == GOODBYE


@pytest_asyncio.fixture
async def goodbye(call, browser, monkeypatch):
    """The goodbye is playing now."""
    await say_goodbye(call, browser, monkeypatch)
    return call


def has_ended(browser):
    return "call_ended" in get_types(browser)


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
async def test_the_call_ends_when_the_goodbye_was_played(goodbye, browser, stand_in):
    assert browser.sounds[-1] == (2).to_bytes(4, "big") + CLIP
    assert not has_ended(browser)

    await finish_reply(goodbye, browser)
    assert not has_ended(browser)  # there may be last words
    await wait_long()
    assert get_types(browser) == ["call_ended", "state"]
    assert not goodbye.listener.is_running()
    await wait_long()
    assert get_sentences(browser) == []
    assert stand_in.requests == []
    assert goodbye.conversation.memory.messages == []
    await goodbye.close()
    traces = read_traces()
    assert [trace["status"] for trace in traces] == ["done", "done"]
    assert "end_noticed" not in traces[1]["marks"]


@pytest.mark.asyncio
async def test_after_the_goodbye_the_user_can_start_again(goodbye, browser):
    await finish_reply(goodbye, browser)
    await wait_long()
    browser.messages.clear()
    goodbye.start()
    await say_everything(goodbye, "")  # a noise must not end the new call
    assert not has_ended(browser)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_the_call_ends_when_the_browser_says_nothing(call, browser, monkeypatch):
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_AFTER_GOODBYE", -0.6)
    await say_goodbye(call, browser, monkeypatch)
    assert not has_ended(browser)
    await browser.wait_for("call_ended")
    assert not call.listener.is_running()


@pytest.mark.asyncio
async def test_the_call_ends_when_the_goodbye_fails(
    call, browser, stand_in, monkeypatch
):
    stand_in.speak_error = ServiceError("The voice is down.")
    await say_goodbye(call, browser, monkeypatch, clip=None)
    await browser.wait_for("call_ended")
    assert " ".join(get_sentences(browser)) == GOODBYE
    assert call.state is State.LISTENING


@pytest.mark.asyncio
async def test_words_after_the_check_in_keep_the_call_open(call, browser, monkeypatch):
    monkeypatch.setattr("server.call.idle.GOODBYE_AFTER", SILENCE)
    await wait_long()
    await finish_reply(call, browser)
    await say_everything(call, "Yes.")
    await finish_reply(call, browser)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
@pytest.mark.parametrize("is_after_sound", [True, False])
@pytest.mark.parametrize(
    "words",
    ["Wait, one more thing.", "Bye. Are you open on Sunday?", "I'm here.", "Yes."],
)
async def test_words_over_the_goodbye_are_answered(
    goodbye, browser, stand_in, monkeypatch, words, is_after_sound
):
    set_heard_seconds(goodbye, 0.5, monkeypatch)
    if is_after_sound:
        await goodbye.finish_playback(goodbye.reply_id)
    browser.messages.clear()
    await say_everything(goodbye, words)
    await finish_reply(goodbye, browser)
    await asyncio.sleep(SILENCE / 2)
    assert not has_ended(browser)
    assert goodbye.listener.is_running()
    assert stand_in.requests == [[{"role": "user", "content": words}]]


@pytest.mark.asyncio
async def test_a_wait_over_the_goodbye_keeps_the_call_open(goodbye, browser, stand_in):
    await say_everything(goodbye, "Wait.")
    assert goodbye.state is State.LISTENING
    await wait_long()
    assert not has_ended(browser)
    assert get_sentences(browser)[-1] == CHECK_IN  # a new silence
    assert stand_in.requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize("words", ["Okay, bye.", "Mm-hmm.", "Goodbye!", GOODBYE])
async def test_a_bye_or_an_echo_does_not_stop_the_goodbye(
    goodbye, browser, stand_in, words
):
    await goodbye.talk_over.pause_agent()  # its voice came before its words
    await say_everything(goodbye, words)
    assert "stop_playback" not in get_types(browser)
    assert browser.messages[-1] == {"type": "resume"}

    await finish_reply(goodbye, browser)
    await browser.wait_for("call_ended")
    assert stand_in.requests == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("words", "ends"), [("Bye.", True), ("One more.", False)])
async def test_the_call_waits_for_the_last_words(
    goodbye, browser, monkeypatch, words, ends
):
    set_heard_seconds(goodbye, 1.0, monkeypatch)
    goodbye.listener.is_in_turn = True
    await finish_reply(goodbye, browser)
    await wait_long()
    assert not has_ended(browser)

    goodbye.listener.is_in_turn = False
    await say_everything(goodbye, words)
    await asyncio.sleep(0.1 + SILENCE)
    assert has_ended(browser) is ends


@pytest.mark.asyncio
async def test_a_yes_over_the_goodbye_approves_nothing(
    call,
    browser,
    reply_with,
    monkeypatch,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])])
    await say_everything(call, "Save tea.")
    await finish_reply(call, browser)
    await say_goodbye(call, browser, monkeypatch)
    set_heard_seconds(call, 0.5, monkeypatch)
    browser.messages.clear()
    await say_everything(call, "Yes.")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [QUESTION]
    assert saved == []


@pytest.mark.asyncio
async def test_a_reminder_during_the_goodbye_comes_after_it(goodbye, browser):
    await goodbye.announce("Time is up: tea.")
    await finish_reply(goodbye, browser)
    await browser.wait_for("turn_done")
    assert has_ended(browser)
    assert get_sentences(browser) == ["Time is up: tea."]


@pytest.mark.asyncio
async def test_a_yes_in_the_next_call_approves_nothing(
    call,
    browser,
    reply_with,
    monkeypatch,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Hello."])
    await say_everything(call, "Save tea.")
    await finish_reply(call, browser)
    await say_goodbye(call, browser, monkeypatch)
    await finish_reply(call, browser)
    await browser.wait_for("call_ended")
    call.start()
    await say_everything(call, "Yes.")
    await browser.wait_for("turn_done")
    assert saved == []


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


@pytest.mark.asyncio
async def test_a_muted_user_gets_no_check_in(call, browser):
    call.set_muted(True)
    await wait_long()
    assert get_sentences(browser) == []
    call.set_muted(False)
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


@pytest.mark.asyncio
async def test_the_next_call_is_not_muted(call, browser):
    call.set_muted(True)
    await call.stop(0.0)
    call.start()
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]
