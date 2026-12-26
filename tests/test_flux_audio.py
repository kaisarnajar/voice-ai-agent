import asyncio
import json

import pytest
from local_deepgram import connect_to
from voice import QUESTION, SILENCE

from server.errors import ServiceError
from server.flux import FluxSpeechToText
from server.state import State

FRAME = bytes(640)  # 20 ms


class PretendFlux:
    def __init__(self):
        self.connections = []  # the sizes of the chunks, for each connection
        self.closed = 0

    async def answer(self, ws):
        sizes = []
        self.connections.append(sizes)
        async for chunk in ws:
            sizes.append(len(chunk))
        self.closed += 1


async def wait_until(is_true):
    async with asyncio.timeout(1):
        while not is_true():
            await asyncio.sleep(0.005)


async def talk(session):
    for frame in QUESTION + SILENCE:
        await session.add_audio(frame)


@pytest.mark.asyncio
async def test_one_connection_hears_everything(session, browser, monkeypatch):
    flux = PretendFlux()
    async with connect_to(flux.answer, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, deepgram)
        session.start()
        await wait_until(lambda: len(flux.connections) == 1)

        await talk(session)
        await browser.wait_for("turn_done")
        assert session.state is State.AGENT_TURN
        await talk(session)  # Flux hears the agent's turn too
        await session.finish_playback()
        await talk(session)

        chunk_count = 3 * len(QUESTION + SILENCE) // 4
        await wait_until(lambda: len(flux.connections[0]) == chunk_count)
        assert set(flux.connections[0]) == {2560}
        assert len(flux.connections) == 1
        await session.close()
        await wait_until(lambda: flux.closed == 1)


@pytest.mark.asyncio
async def test_stop_closes_it_and_start_opens_a_new_one(session, monkeypatch):
    flux = PretendFlux()
    async with connect_to(flux.answer, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, deepgram)
        session.start()
        await wait_until(lambda: len(flux.connections) == 1)
        await session.stop()
        await wait_until(lambda: flux.closed == 1)

        for _ in range(4):
            await session.add_audio(FRAME)  # after Stop, so nobody hears it
        session.start()
        for _ in range(8):
            await session.add_audio(FRAME)
        await wait_until(lambda: flux.connections == [[], [2560, 2560]])
        await session.close()


@pytest.mark.asyncio
async def test_the_agent_still_answers_when_flux_fails(
    session, browser, monkeypatch, caplog
):
    async def fail(ws):
        await ws.send(json.dumps({"type": "Error"}))

    async with connect_to(fail, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, deepgram)
        session.start()
        await wait_until(lambda: "Flux stopped" in caplog.text)
        assert ServiceError.__name__ in caplog.text
        await talk(session)
        await browser.wait_for("turn_done")
        assert session.listener.frames.qsize() == 0
        await session.close()
