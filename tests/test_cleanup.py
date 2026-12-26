import asyncio
from contextlib import asynccontextmanager

import pytest
from voice import QUESTION, SILENCE

from server.main import voice_connection
from server.session import Session
from server.state import Event

FRAME = bytes(640)


class StandInSocket:
    def __init__(self):
        self.has_sound = asyncio.Event()

    async def send_json(self, message):
        pass

    async def send_bytes(self, sound):
        self.has_sound.set()


@pytest.fixture
def closed_voices(stand_in, monkeypatch):
    closed = []
    normal_open_stream = stand_in.open_stream

    async def never_finish(messages):
        yield "One. "
        await asyncio.sleep(60)

    @asynccontextmanager
    async def open_stream():
        async with normal_open_stream() as stream:
            try:
                yield stream
            finally:
                await asyncio.sleep(0.05)
                closed.append("voice")

    monkeypatch.setattr(stand_in, "stream_reply", never_finish)
    monkeypatch.setattr(stand_in, "open_stream", open_stream)
    return closed


async def ask(session):
    session.page.ws.has_sound.clear()
    await session.handle(Event.SPEECH_STARTED)
    await session.add_audio(FRAME)
    await session.handle(Event.SPEECH_ENDED)
    await session.page.ws.has_sound.wait()


@pytest.mark.asyncio
async def test_no_task_is_left_after_closing(services, closed_voices):
    session = Session(StandInSocket(), services)
    await ask(session)
    await session.close()

    assert closed_voices == ["voice"]
    assert asyncio.all_tasks() == {asyncio.current_task()}


@pytest.mark.asyncio
async def test_a_stopped_turn_is_closed_too(services, closed_voices):
    session = Session(StandInSocket(), services)
    await ask(session)
    await session.stop()
    await ask(session)
    await session.close()

    assert closed_voices == ["voice", "voice"]
    assert asyncio.all_tasks() == {asyncio.current_task()}


@pytest.mark.asyncio
async def test_closing_without_a_question_works(services):
    await Session(StandInSocket(), services).close()


class LeavingSocket(StandInSocket):
    def __init__(self):
        super().__init__()
        self.messages = [{"bytes": frame} for frame in QUESTION + SILENCE]

    async def accept(self):
        pass

    async def receive(self):
        if self.messages:
            return {"type": "websocket.receive", **self.messages.pop(0)}
        await self.has_sound.wait()
        return {"type": "websocket.disconnect"}


@pytest.mark.asyncio
async def test_leaving_in_the_middle_of_an_answer_stops_everything(closed_voices):
    await voice_connection(LeavingSocket())

    assert closed_voices == ["voice"]
    assert asyncio.all_tasks() == {asyncio.current_task()}
