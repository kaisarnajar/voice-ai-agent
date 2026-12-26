import asyncio
import json

import pytest
from local_deepgram import connect_to

from server.flux import FluxSpeechToText
from server.state import State

FRAME = bytes(640)  # 20 ms
STARTED = {"type": "TurnInfo", "event": "StartOfTurn", "transcript": "My order"}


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


def add_frames(session, count):
    for _ in range(count):
        session.add_audio(FRAME)


@pytest.mark.asyncio
async def test_one_connection_hears_every_state(session, monkeypatch):
    flux = PretendFlux()
    async with connect_to(flux.answer, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, deepgram)
        session.start()
        for state in State:
            session.state = state
            add_frames(session, 8)

        await wait_until(lambda: flux.connections == [[2560] * 6])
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

        add_frames(session, 4)  # after Stop, so nobody hears it
        session.start()
        add_frames(session, 8)
        await wait_until(lambda: flux.connections == [[], [2560, 2560]])
        await session.close()


@pytest.mark.asyncio
async def test_a_lost_connection_is_explained(session, browser, monkeypatch):
    async def leave_while_the_user_talks(ws):
        await ws.send(json.dumps(STARTED))

    async with connect_to(leave_while_the_user_talks, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, deepgram)
        session.start()
        problem = await browser.wait_for("turn_failed")
        assert problem["message"] == (
            "We lost the connection to Deepgram. Press Stop, and then Start."
        )
        await wait_until(lambda: session.state is State.LISTENING)
        add_frames(session, 4)
        assert session.listener.frames.empty()
        await session.close()
