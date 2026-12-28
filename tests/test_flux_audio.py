import pytest
from local_deepgram import connect_to, wait_until

from server.call.state import State
from server.hearing.flux import FluxSpeechToText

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


def add_frames(session, count):
    for _ in range(count):
        session.add_audio(FRAME)


@pytest.mark.asyncio
async def test_one_connection_hears_every_state(session, monkeypatch):
    flux = PretendFlux()
    async with connect_to(flux.answer, monkeypatch) as deepgram:
        session.listener.flux = FluxSpeechToText("test-model", 0.7, 0.4, deepgram)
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
        session.listener.flux = FluxSpeechToText("test-model", 0.7, 0.4, deepgram)
        session.start()
        await wait_until(lambda: len(flux.connections) == 1)
        await session.stop(heard_seconds=0)
        await wait_until(lambda: flux.closed == 1)

        add_frames(session, 4)  # after Stop, so nobody hears it
        session.start()
        add_frames(session, 8)
        await wait_until(lambda: flux.connections == [[], [2560, 2560]])
        await session.close()
