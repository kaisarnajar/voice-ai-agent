import asyncio

import pytest
from fastapi.testclient import TestClient

from benchmarks.simulate import QUESTION_FILE, read_sound, split_into_frames
from server.errors import ServiceError
from server.main import app
from server.session import EARLIER_FRAMES
from server.state import State

QUESTION = split_into_frames(read_sound(QUESTION_FILE))
SILENCE = [bytes(640)] * 50  # one second


def talk(session):
    for frame in QUESTION + SILENCE:
        session.add_audio(frame)


@pytest.mark.asyncio
async def test_a_question_works_without_the_button(session, browser, stand_in):
    talk(session)
    await browser.wait_for("turn_done")

    assert session.state is State.AGENT_TURN
    assert len(stand_in.requests) == 1
    # Deepgram gets the question itself, and the silence that ended it.
    assert set(stand_in.frames) <= set(QUESTION + SILENCE)
    assert len(stand_in.frames) > len(QUESTION) / 2


@pytest.mark.asyncio
async def test_the_sound_just_before_the_start_is_sent_too(session, browser, stand_in):
    sound = SILENCE + QUESTION + SILENCE
    for number, frame in enumerate(sound):
        session.add_audio(frame)
        if session.state is State.USER_SPEAKING:
            break
    for frame in sound[number + 1 :]:
        session.add_audio(frame)
    await browser.wait_for("turn_done")

    first = number - EARLIER_FRAMES
    assert stand_in.frames == sound[first : first + len(stand_in.frames)]


@pytest.mark.asyncio
async def test_the_agents_own_voice_is_not_kept(session, browser, stand_in):
    talk(session)
    await browser.wait_for("turn_done")
    talk(session)  # its own voice, from the speakers
    session.finish_playback()
    stand_in.frames.clear()

    session.press_button()
    session.add_audio(b"new")
    session.release_button()
    await asyncio.sleep(0.01)
    assert stand_in.frames == [b"new"]


@pytest.mark.asyncio
async def test_the_silence_counts_as_waiting(session, browser):
    talk(session)
    done = await browser.wait_for("turn_done")

    assert done["marks"]["silence_done"] == 704  # 22 chunks of 32 ms
    assert 704 <= done["marks"]["stt_done"] < 804


@pytest.mark.asyncio
async def test_silence_starts_nothing(session, browser):
    for frame in SILENCE:
        session.add_audio(frame)
    await asyncio.sleep(0.01)

    assert browser.messages == []
    assert session.state is State.LISTENING


@pytest.mark.asyncio
async def test_the_agent_does_not_answer_its_own_voice(session, browser, stand_in):
    talk(session)
    await browser.wait_for("turn_done")
    talk(session)  # its own voice, from the speakers
    await asyncio.sleep(0.01)

    assert len(stand_in.requests) == 1
    assert session.state is State.AGENT_TURN


@pytest.mark.asyncio
async def test_a_failed_turn_listens_again(session, browser, stand_in):
    stand_in.speak_error = ServiceError("Deepgram took too long.")
    talk(session)
    await browser.wait_for("turn_failed")
    await asyncio.sleep(0.01)

    assert session.state is State.LISTENING

    stand_in.speak_error = None
    talk(session)
    await browser.wait_for("turn_done")


@pytest.mark.asyncio
async def test_a_pause_does_not_end_the_question_while_the_button_is_held(session):
    session.press_button()
    talk(session)
    assert session.state is State.USER_SPEAKING

    session.release_button()
    assert session.state is State.AGENT_TURN
    await session.close()


def test_after_the_answer_the_next_question_works():
    with TestClient(app).websocket_connect("/ws") as ws:
        for _ in range(2):
            for frame in QUESTION + SILENCE:
                ws.send_bytes(frame)
            wait_for_turn_done(ws)
            ws.send_json({"type": "playback_done"})


def wait_for_turn_done(ws):
    while True:
        message = ws.receive()
        assert "turn_failed" not in message.get("text", "")
        if "turn_done" in message.get("text", ""):
            return
