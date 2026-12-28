import asyncio
import math

import pytest
import pytest_asyncio

from server.call.state import State
from server.hearing.flux import FluxEvent, TurnChange
from server.speaking.spoken_answer import INTERRUPTED

QUESTION = "What about Mars?"
TWO_SENTENCES = "Mars is red. Do you want to hear more?"
EARLY_CHANGES = [TurnChange.PROBABLY_ENDED, TurnChange.RESUMED]


def get_types(browser):
    return [message["type"] for message in browser.messages]


async def say(session, text, change=TurnChange.UPDATED):
    await session.follow_speech(FluxEvent(change, text))


async def say_everything(session, *texts):
    await say(session, texts[0], TurnChange.STARTED)
    for text in texts[1:]:
        await say(session, text)
    await say(session, texts[-1], TurnChange.ENDED)


@pytest_asyncio.fixture
async def asked_session(session, browser):
    """The user has asked "Hello.", and the browser says that 0.4 s were heard."""

    async def answer_the_server():
        await browser.wait_for("stop_playback")
        session.receive_heard_seconds(1, 0.4)

    page = asyncio.create_task(answer_the_server())
    await say_everything(session, "Hello.")
    yield session
    page.cancel()
    await session.close()


@pytest_asyncio.fixture
async def speaking_session(asked_session, browser):
    await browser.wait_for("turn_done")
    browser.messages.clear()
    return asked_session


@pytest.mark.asyncio
async def test_a_new_question_stops_the_agent_and_is_answered(
    speaking_session, browser, stand_in
):
    await say_everything(speaking_session, "What", "What about", QUESTION)
    await browser.wait_for("turn_done")

    assert get_types(browser)[:2] == ["stop_playback", "state"]
    assert stand_in.requests[1] == [
        {"role": "user", "content": "Hello."},
        {"role": "assistant", "content": f"Answer… {INTERRUPTED}"},
        {"role": "user", "content": QUESTION},
    ]


@pytest.mark.asyncio
async def test_the_agent_stops_at_the_second_real_word(speaking_session, browser):
    await say(speaking_session, "Okay what", TurnChange.STARTED)
    assert speaking_session.state is State.AGENT_TURN
    assert browser.messages == []

    await say(speaking_session, "Okay what about")
    assert speaking_session.state is State.USER_SPEAKING
    live_text = {"type": "live_text", "text": "Okay what about"}
    assert browser.messages[-2:] == [
        {"type": "state", "state": "user_speaking"},
        live_text,
    ]


@pytest.mark.asyncio
async def test_listening_sounds_change_nothing(speaking_session, browser, stand_in):
    await say_everything(speaking_session, "Okay", "Okay. Mm-hmm.")
    assert speaking_session.state is State.AGENT_TURN
    assert browser.messages == []
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_one_real_word_counts_when_the_user_has_finished(
    speaking_session, browser, stand_in
):
    await say_everything(speaking_session, "Why?")
    await browser.wait_for("turn_done")
    assert stand_in.requests[1][-1]["content"] == "Why?"


@pytest.mark.asyncio
async def test_real_words_count_without_a_pause(speaking_session, browser):
    assert not speaking_session.talk_over.is_paused  # for example, after a long noise
    await say(speaking_session, QUESTION)
    assert "stop_playback" in get_types(browser)


@pytest.mark.asyncio
async def test_the_user_goes_on_while_the_agent_is_thinking(
    session, browser, stand_in, monkeypatch
):
    normal_reply = stand_in.stream_reply

    async def think_forever(request):
        await asyncio.sleep(60)
        yield "Never."

    monkeypatch.setattr(stand_in, "stream_reply", think_forever)
    await say_everything(session, "Tell me about")
    await browser.wait_for("question")
    browser.messages.clear()

    monkeypatch.setattr(stand_in, "stream_reply", normal_reply)
    await say_everything(session, "the moon please.")
    await browser.wait_for("turn_done")
    await session.close()

    assert "stop_playback" not in get_types(browser)
    assert stand_in.requests[-1] == [
        {"role": "user", "content": "Tell me about"},
        {"role": "assistant", "content": INTERRUPTED},
        {"role": "user", "content": "the moon please."},
    ]


@pytest.mark.asyncio
async def test_the_end_of_the_old_sound_does_not_end_the_new_question(session, browser):
    await say_everything(session, "Hello.")
    await browser.wait_for("turn_done")
    interruption = asyncio.create_task(say(session, QUESTION))
    await browser.wait_for("stop_playback")

    await session.finish_playback(1)  # sent just before the browser was asked
    assert session.state is State.USER_SPEAKING
    session.receive_heard_seconds(1, 1.0)
    await interruption
    assert session.state is State.USER_SPEAKING
    await session.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["Stop.", "Please stop talking."])
async def test_after_a_stop_word_the_agent_is_silent(
    speaking_session, browser, stand_in, text
):
    await say_everything(speaking_session, text)
    assert speaking_session.state is State.LISTENING
    assert "stop_playback" in get_types(browser)
    assert "question" not in get_types(browser)
    assert browser.messages[-1] == {"type": "state", "state": "listening"}
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_after_a_stop_word_the_agent_still_knows_what_was_heard(
    speaking_session, browser, stand_in
):
    await say_everything(speaking_session, "Stop.")
    await say_everything(speaking_session, "Go on.")
    await browser.wait_for("turn_done")
    assert stand_in.requests[1] == [
        {"role": "user", "content": "Hello."},
        {"role": "assistant", "content": f"Answer… {INTERRUPTED}"},
        {"role": "user", "content": "Go on."},
    ]


@pytest.mark.asyncio
async def test_a_question_after_a_stop_word_is_answered(
    speaking_session, browser, stand_in
):
    await say_everything(speaking_session, "Stop, what about Mars?")
    await browser.wait_for("turn_done")
    assert stand_in.requests[1][-1]["content"] == "Stop, what about Mars?"


@pytest_asyncio.fixture
async def asking_session(session, browser, stand_in, monkeypatch):
    """The agent says TWO_SENTENCES, each one second long."""
    normal_reply = stand_in.stream_reply

    async def ask_back(request):
        stand_in.requests.append(request.messages)
        yield TWO_SENTENCES

    monkeypatch.setattr(stand_in, "stream_reply", ask_back)
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    await say_everything(session, "Hello.")
    await browser.wait_for("turn_done")
    monkeypatch.setattr(stand_in, "stream_reply", normal_reply)
    browser.messages.clear()
    yield session
    await session.close()


def set_heard_seconds(session, seconds, monkeypatch):
    monkeypatch.setattr(session.page.playback_clock, "read", lambda: seconds)


@pytest.mark.asyncio
async def test_a_yes_over_a_question_is_answered(
    asking_session, browser, stand_in, monkeypatch
):
    set_heard_seconds(asking_session, 1.5, monkeypatch)
    await say_everything(asking_session, "Yes.")
    await browser.wait_for("turn_done")
    assert "stop_playback" in get_types(browser)
    assert stand_in.requests[1] == [
        {"role": "user", "content": "Hello."},
        {"role": "assistant", "content": TWO_SENTENCES},
        {"role": "user", "content": "Yes."},
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(("text", "heard_seconds"), [("Yes.", 0.5), ("Mm-hmm.", 1.5)])
async def test_other_listening_sounds_do_not_answer_the_question(
    asking_session, browser, stand_in, monkeypatch, text, heard_seconds
):
    set_heard_seconds(asking_session, heard_seconds, monkeypatch)
    await say_everything(asking_session, text)
    assert asking_session.state is State.AGENT_TURN
    assert browser.messages == []
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_a_yes_from_before_the_question_is_not_an_answer(
    asking_session, stand_in, monkeypatch
):
    set_heard_seconds(asking_session, 0.9, monkeypatch)
    await say(asking_session, "Yes", TurnChange.STARTED)
    set_heard_seconds(asking_session, 1.5, monkeypatch)
    await say(asking_session, "Yes.", TurnChange.ENDED)
    assert asking_session.state is State.AGENT_TURN
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_the_agent_does_not_interrupt_itself(
    asking_session, browser, stand_in, monkeypatch
):
    set_heard_seconds(asking_session, 1.9, monkeypatch)
    await say_everything(asking_session, "Mars", "Mars is", "Mars is read.")
    await say_everything(asking_session, "Do you", "Do you want to hear")
    assert asking_session.state is State.AGENT_TURN
    assert browser.messages == []
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_the_users_words_after_an_echo_stop_the_agent(
    asking_session, browser, stand_in, monkeypatch
):
    set_heard_seconds(asking_session, 0.9, monkeypatch)
    await say(asking_session, "Mars is red.", TurnChange.STARTED)
    assert asking_session.state is State.AGENT_TURN

    await say(asking_session, "Mars is red. What about Venus?")
    assert asking_session.state is State.USER_SPEAKING
    await say(asking_session, "Mars is red. What about Venus?", TurnChange.ENDED)
    await browser.wait_for("turn_done")
    assert len(stand_in.requests) == 2


@pytest.mark.asyncio
async def test_words_the_agent_has_not_said_yet_are_not_an_echo(
    asking_session, browser, monkeypatch
):
    set_heard_seconds(asking_session, 0.5, monkeypatch)
    await say(asking_session, "Do you want to hear", TurnChange.STARTED)
    assert asking_session.state is State.USER_SPEAKING


@pytest.mark.asyncio
async def test_a_late_echo_is_not_a_new_question(asking_session, stand_in, monkeypatch):
    set_heard_seconds(asking_session, 2.0, monkeypatch)
    await asking_session.finish_playback(1)
    await say_everything(asking_session, "to hear more?")
    assert asking_session.state is State.LISTENING
    assert len(stand_in.requests) == 1


@pytest.mark.asyncio
async def test_the_user_may_repeat_the_agents_words_after_the_answer(
    asking_session, browser, stand_in, monkeypatch
):
    set_heard_seconds(asking_session, 2.0, monkeypatch)
    await asking_session.finish_playback(1)
    asking_session.talk_over.reply_ended_at = -math.inf  # long ago
    await say_everything(asking_session, "Hear more.")
    await browser.wait_for("turn_done")
    assert stand_in.requests[1][-1]["content"] == "Hear more."


@pytest.mark.asyncio
async def test_only_the_real_end_starts_the_answer(session, browser, stand_in):
    await say(session, "Hello", TurnChange.STARTED)
    await say(session, "Hello.", TurnChange.PROBABLY_ENDED)
    await say(session, "Hello, how", TurnChange.RESUMED)
    await say(session, "Hello, how are you?", TurnChange.PROBABLY_ENDED)
    assert session.state is State.USER_SPEAKING
    assert not session.turn_tasks

    await say(session, "Hello, how are you?", TurnChange.ENDED)
    await browser.wait_for("turn_done")
    assert stand_in.requests[-1][-1]["content"] == "Hello, how are you?"
    await session.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("change", EARLY_CHANGES)
async def test_nothing_happens_when_nobody_has_the_turn(session, browser, change):
    await say(session, "Hello.", change)
    assert session.state is State.LISTENING
    assert browser.messages == []


@pytest.mark.asyncio
@pytest.mark.parametrize("change", [TurnChange.UPDATED, *EARLY_CHANGES])
async def test_over_the_agent_they_count_like_an_update(
    speaking_session,
    change,
):
    await say(speaking_session, "Okay", TurnChange.STARTED)
    await say(speaking_session, "Okay.", change)
    assert speaking_session.state is State.AGENT_TURN

    await say(speaking_session, "Okay, what about Mars?", change)
    assert speaking_session.state is State.USER_SPEAKING
