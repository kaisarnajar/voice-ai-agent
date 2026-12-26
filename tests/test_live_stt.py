import asyncio
from contextlib import asynccontextmanager

import pytest

from server.errors import ServiceError
from server.speech import MAX_FRAMES, LiveSpeech
from server.state import Event

FRAME = bytes(640)


@pytest.mark.asyncio
async def test_text_reaches_the_page_while_the_user_is_talking(session, browser):
    await session.handle(Event.SPEECH_STARTED)
    await session.add_audio(FRAME)
    live_text = await browser.wait_for("live_text")
    assert live_text == {"type": "live_text", "sure": "", "guess": "Hel"}

    await session.handle(Event.SPEECH_ENDED)
    assert await browser.wait_for("question") == {"type": "question", "text": "Hello?"}
    await browser.wait_for("turn_done")


@pytest.mark.asyncio
async def test_words_before_the_connection_is_open_are_not_lost(
    session, browser, services, stand_in, monkeypatch
):
    normal_open_stream = services.speech_to_text.open_stream

    @asynccontextmanager
    async def open_slowly():
        await asyncio.sleep(0.05)
        async with normal_open_stream() as stream:
            yield stream

    monkeypatch.setattr(services.speech_to_text, "open_stream", open_slowly)
    await session.handle(Event.SPEECH_STARTED)
    await session.add_audio(b"one")
    await session.add_audio(b"two")
    await session.handle(Event.SPEECH_ENDED)
    await session.add_audio(b"after the question")
    await browser.wait_for("turn_done")
    assert stand_in.frames == [b"one", b"two"]


@pytest.mark.asyncio
async def test_a_problem_is_shown_only_after_the_user_has_finished(
    session, browser, stand_in
):
    stand_in.hear_error = ServiceError("We could not reach Deepgram.")
    await session.handle(Event.SPEECH_STARTED)
    await session.add_audio(FRAME)
    await asyncio.sleep(0.05)
    assert browser.messages == [{"type": "state", "state": "user_speaking"}]

    await session.handle(Event.SPEECH_ENDED)
    problem = await browser.wait_for("turn_failed")
    assert problem["message"] == "We could not reach Deepgram."


@pytest.mark.asyncio
async def test_the_clock_starts_when_the_user_stops_talking(session, browser):
    await session.handle(Event.SPEECH_STARTED)
    await session.add_audio(FRAME)
    await asyncio.sleep(0.2)
    await session.handle(Event.SPEECH_ENDED)
    done = await browser.wait_for("turn_done")
    assert 0 <= done["marks"]["stt_done"] < 100


@pytest.mark.asyncio
async def test_after_one_minute_we_stop_listening():
    speech = LiveSpeech()
    for _ in range(MAX_FRAMES + 100):
        speech.add(FRAME)
    frames = [frame async for frame in speech.read()]
    assert len(frames) == MAX_FRAMES
