import asyncio

import pytest
import pytest_asyncio
from fastapi import WebSocketDisconnect
from test_barge_in import get_types, say, say_everything, set_heard_seconds
from traces import read_traces

from server.audio import TTS_BYTES_PER_SECOND
from server.call.state import State
from server.errors import ServiceError
from server.hearing.flux import TurnChange
from server.speaking.canned import LINES
from server.speaking.spoken_answer import SpokenAnswer

CLIP = b"\1\2" * TTS_BYTES_PER_SECOND  # 2 seconds
PROBLEM = "Claude took too long."


@pytest.fixture
def clip(services):
    services.canned_audio.save(LINES["error"], CLIP)


@pytest_asyncio.fixture
async def failed_session(session, browser, clip, stand_in):
    """It has failed before the first sound."""
    stand_in.speak_error = ServiceError(PROBLEM)
    await say_everything(session, "Hello.")
    await browser.wait_for("turn_done")
    yield session
    await session.close()


@pytest.fixture
def fail_in_the_middle(browser, stand_in, monkeypatch):
    async def stream_reply(request):
        yield "One. Two"
        await browser.wait_for("audio_start")
        await asyncio.sleep(0.01)
        raise ServiceError(PROBLEM)

    monkeypatch.setattr(stand_in, "stream_reply", stream_reply)


@pytest.mark.asyncio
async def test_a_failure_before_any_sound_is_heard(failed_session, browser):
    types = get_types(browser)
    after_failure = ["turn_failed", "state", "audio_start", "turn_done"]
    assert types[types.index("turn_failed") :] == after_failure
    marks = browser.messages[-2]["marks"]
    assert {"first_words", "first_sentence", "first_audio"} <= marks.keys()
    assert browser.sounds == [(1).to_bytes(4, "big") + CLIP]
    assert failed_session.state is State.AGENT_TURN

    await failed_session.finish_playback(1)
    assert failed_session.state is State.LISTENING
    assert failed_session.conversation.memory.messages == []
    await failed_session.close()
    assert [trace["status"] for trace in read_traces()] == ["failed"]


@pytest.mark.asyncio
@pytest.mark.parametrize("has_clip", [True, False])
async def test_the_sound_of_the_answer_is_not_cut(
    session, browser, services, fail_in_the_middle, has_clip
):
    if has_clip:
        services.canned_audio.save(LINES["error"], CLIP)
    await say_everything(session, "Hello.")
    await browser.wait_for("turn_done")
    sounds = [sound[4:] for sound in browser.sounds]
    assert sounds == ([b"One.", CLIP] if has_clip else [b"One."])
    assert get_types(browser).count("audio_start") == 1
    assert session.state is State.AGENT_TURN
    await session.finish_playback(1)
    assert session.state is State.LISTENING
    await session.close()


@pytest.mark.asyncio
async def test_an_echo_of_the_line_is_not_the_user(failed_session):
    await say_everything(failed_session, LINES["error"])
    assert failed_session.state is State.AGENT_TURN


@pytest.mark.asyncio
async def test_the_user_can_talk_over_the_line(failed_session, browser, monkeypatch):
    set_heard_seconds(failed_session, 1, monkeypatch)
    await say(failed_session, "What about Mars", TurnChange.STARTED)
    assert failed_session.state is State.USER_SPEAKING
    assert "stop_playback" in get_types(browser)
    assert failed_session.conversation.memory.messages == []


@pytest.mark.asyncio
async def test_stop_during_the_line(failed_session, browser):
    await failed_session.stop(heard_seconds=1)
    assert failed_session.state is State.LISTENING
    assert failed_session.conversation.memory.messages == []

    # A failure that is reported only now stays silent.
    await failed_session.show_turn_problem(failed_session.talk_over.notes.trace, "")
    assert len(browser.sounds) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "state"),
    [
        (ValueError("A bug."), State.LISTENING),
        (WebSocketDisconnect(), State.AGENT_TURN),
    ],
)
async def test_a_problem_with_the_line_itself_is_the_end(
    session, browser, clip, stand_in, monkeypatch, error, state
):
    async def fail(sound):
        raise error

    monkeypatch.setattr(browser, "send_bytes", fail)
    stand_in.speak_error = ServiceError(PROBLEM)
    await say_everything(session, "Hello.")
    await browser.wait_for("audio_start")
    await asyncio.sleep(0.01)
    assert get_types(browser).count("turn_failed") == 1
    assert session.state is state
    await session.close()


@pytest.mark.asyncio
async def test_the_next_reminder_waits_for_the_line(failed_session):
    await failed_session.announce("Time is up: tea.")
    assert failed_session.reply_id == 1
    await failed_session.finish_playback(1)
    assert failed_session.reply_id == 2


@pytest.mark.parametrize(
    ("line_start", "sentences", "ends"),
    [
        (0.0, ["Sorry."], [2.0]),
        (1.0, ["One.", "Sorry."], [1.0, 3.0]),
        (1.5, ["One.", "Two.", "Sorry."], [1.0, 1.5, 3.5]),
    ],
)
def test_only_sentences_with_sound_stay_before_the_line(line_start, sentences, ends):
    answer = SpokenAnswer()
    answer.sentences = ["One.", "Two.", "Three."]
    answer.sentence_ends = [1.0] if line_start else []
    answer.end_with("Sorry.", line_start, line_start + 2)
    assert (answer.sentences, answer.sentence_ends) == (sentences, ends)
