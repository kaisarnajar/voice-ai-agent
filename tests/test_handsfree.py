import asyncio

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from voice import QUESTION, SILENCE, START_TALKING

from benchmarks.caller import QUESTION_FILE, read_sound, split_into_frames
from server.call.state import State
from server.errors import ServiceError
from server.main import app


def talk(session, frames=QUESTION):
    for frame in frames:
        session.add_audio(frame)


async def finish_answer(session, browser):
    done = await browser.wait_for("turn_done")
    browser.messages.clear()
    await session.finish_playback(done["reply_id"])


def get_states(browser):
    return [m["state"] for m in browser.messages if m["type"] == "state"]


@pytest_asyncio.fixture
async def listening_session(session):
    session.start()
    yield session
    await session.close()


@pytest.mark.asyncio
async def test_the_page_follows_a_whole_turn(listening_session, browser):
    talk(listening_session)
    done = await browser.wait_for("turn_done")
    await listening_session.finish_playback(done["reply_id"])

    states = ["user_speaking", "thinking", "speaking", "listening"]
    assert get_states(browser) == states


@pytest.mark.asyncio
async def test_words_appear_while_the_user_is_talking(listening_session, browser):
    talk(listening_session, START_TALKING)
    live_text = await browser.wait_for("live_text")
    assert live_text == {"type": "live_text", "text": "Hel"}
    assert listening_session.state is State.USER_SPEAKING

    talk(listening_session, [SILENCE])
    assert await browser.wait_for("question") == {"type": "question", "text": "Hello?"}


@pytest.mark.asyncio
async def test_the_wait_begins_when_the_voice_stops(listening_session, browser):
    recording = split_into_frames(read_sound(QUESTION_FILE))
    talk(listening_session, [frame for frame in recording if any(frame)])
    await asyncio.sleep(0.1)
    talk(listening_session, [SILENCE])

    done = await browser.wait_for("turn_done")
    assert 100 <= done["marks"]["end_noticed"] < 300


@pytest.mark.asyncio
async def test_a_voice_the_stopwatch_did_not_hear_is_still_answered(
    listening_session, browser
):
    talk(listening_session)  # only Flux takes this for a voice
    done = await browser.wait_for("turn_done")
    assert "end_noticed" not in done["marks"]


@pytest.mark.asyncio
async def test_silence_starts_nothing(listening_session, browser):
    talk(listening_session, [SILENCE] * 50)
    await asyncio.sleep(0.01)

    assert browser.messages == []
    assert listening_session.state is State.LISTENING


@pytest.mark.asyncio
async def test_an_empty_turn_goes_back_to_listening(
    listening_session, browser, stand_in
):
    stand_in.question = ""
    talk(listening_session)
    await asyncio.sleep(0.01)
    assert get_states(browser) == ["user_speaking", "listening"]
    assert stand_in.requests == []

    stand_in.question = "Hello?"
    talk(listening_session)
    await browser.wait_for("turn_done")


@pytest_asyncio.fixture
async def overlapping_session(listening_session, browser, stand_in):
    """The user starts to speak, and then the answer ends."""
    stand_in.question = "Hello."
    talk(listening_session)
    await browser.wait_for("turn_done")
    talk(listening_session, START_TALKING)
    await asyncio.sleep(0.01)
    await finish_answer(listening_session, browser)
    return listening_session


@pytest.mark.asyncio
async def test_a_question_that_starts_as_the_answer_ends_is_kept(
    overlapping_session, browser, stand_in
):
    assert overlapping_session.state is State.USER_SPEAKING
    assert get_states(browser) == ["user_speaking"]

    stand_in.question = "What about Mars?"
    talk(overlapping_session, [SILENCE])
    await browser.wait_for("turn_done")
    assert len(stand_in.requests) == 2
    assert stand_in.requests[1][-1]["content"] == "What about Mars?"


@pytest.mark.asyncio
async def test_a_listening_sound_as_the_answer_ends_gets_no_reply(
    overlapping_session, browser, stand_in
):
    stand_in.question = "Mm-hmm."
    talk(overlapping_session, [SILENCE])
    await asyncio.sleep(0.01)
    assert get_states(browser) == ["user_speaking", "listening"]
    assert len(stand_in.requests) == 1

    stand_in.question = "Okay."  # now nobody else is speaking
    talk(overlapping_session)
    await browser.wait_for("turn_done")
    assert len(stand_in.requests) == 2


@pytest.mark.asyncio
async def test_a_yes_as_the_question_ends_is_answered(
    overlapping_session, browser, stand_in
):
    overlapping_session.talk_over.is_over_question = True
    stand_in.question = "Yes."
    talk(overlapping_session, [SILENCE])
    await browser.wait_for("turn_done")
    assert stand_in.requests[1][-1]["content"] == "Yes."


@pytest.mark.asyncio
async def test_a_failed_turn_listens_again(listening_session, browser, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    talk(listening_session)
    await browser.wait_for("turn_failed")
    await asyncio.sleep(0.01)
    assert listening_session.state is State.LISTENING

    stand_in.speak_error = None
    talk(listening_session)
    await browser.wait_for("turn_done")


@pytest.mark.asyncio
async def test_stop_in_the_middle_of_a_question(listening_session, browser, stand_in):
    talk(listening_session, START_TALKING)
    await browser.wait_for("live_text")
    await listening_session.stop(heard_seconds=0)
    assert get_states(browser) == ["user_speaking", "listening"]

    listening_session.start()
    talk(listening_session)
    await browser.wait_for("turn_done")
    assert len(stand_in.requests) == 1


def test_after_the_answer_the_next_question_works(stand_in):
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        for reply_id, question in [(1, "Hello?"), (2, "How are you?")]:
            stand_in.question = question
            for frame in QUESTION:
                ws.send_bytes(frame)
            wait_for_turn_done(ws)
            ws.send_json({"type": "playback_done", "reply_id": reply_id})


def wait_for_turn_done(ws):
    while True:
        message = ws.receive()
        assert "turn_failed" not in message.get("text", "")
        if "turn_done" in message.get("text", ""):
            return
