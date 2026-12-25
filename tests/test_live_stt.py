"""Tests for understanding the user while they are still talking."""

import asyncio
from contextlib import asynccontextmanager

import pytest

from server.errors import ServiceError
from server.session import Session
from server.speech import MAX_FRAMES, LiveSpeech

FRAME = bytes(640)


class StandInSocket:
    """Plays the browser, and remembers the messages it gets."""

    def __init__(self):
        self.messages = []
        self.changed = asyncio.Event()

    async def send_json(self, message):
        self.messages.append(message)
        self.changed.set()

    async def send_bytes(self, sound):
        pass

    async def wait_for(self, message_type):
        """Wait until this kind of message has arrived, and return it."""
        async with asyncio.timeout(1):
            while True:
                for message in self.messages:
                    if message["type"] == message_type:
                        return message
                self.changed.clear()
                await self.changed.wait()


@pytest.fixture
def browser():
    return StandInSocket()


@pytest.fixture
def session(browser, services):
    return Session(browser, services)


@pytest.mark.asyncio
async def test_text_reaches_the_page_before_the_button_is_released(session, browser):
    session.start_listening()
    session.add_audio(FRAME)
    live_text = await browser.wait_for("live_text")
    assert live_text == {"type": "live_text", "sure": "", "guess": "Hel"}

    session.finish_listening()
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
    session.start_listening()
    session.add_audio(b"one")
    session.add_audio(b"two")
    session.finish_listening()
    session.add_audio(b"after the button")
    await browser.wait_for("turn_done")
    assert stand_in.frames == [b"one", b"two"]


@pytest.mark.asyncio
async def test_a_problem_is_shown_only_after_the_user_has_finished(
    session, browser, stand_in
):
    stand_in.hear_error = ServiceError("We could not reach Deepgram.")
    session.start_listening()
    session.add_audio(FRAME)
    await asyncio.sleep(0.05)
    assert browser.messages == []

    session.finish_listening()
    problem = await browser.wait_for("turn_failed")
    assert problem["message"] == "We could not reach Deepgram."


@pytest.mark.asyncio
async def test_the_clock_starts_when_the_user_stops_talking(session, browser):
    session.start_listening()
    session.add_audio(FRAME)
    await asyncio.sleep(0.2)
    session.finish_listening()
    done = await browser.wait_for("turn_done")
    assert 0 <= done["marks"]["stt_done"] < 100  # milliseconds


@pytest.mark.asyncio
async def test_after_one_minute_we_stop_listening():
    speech = LiveSpeech()
    for _ in range(MAX_FRAMES + 100):
        speech.add(FRAME)
    # This ends by itself, although the user is still talking.
    frames = [frame async for frame in speech.read()]
    assert len(frames) == MAX_FRAMES
