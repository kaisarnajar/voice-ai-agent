import json
from contextlib import asynccontextmanager

import pytest
from local_deepgram import connect_to

from server.errors import ServiceError
from server.flux import FluxEvent, FluxSpeechToText, TurnChange

FRAME = bytes(640)  # 20 ms


def make_turn_info(event, text):
    return json.dumps({"type": "TurnInfo", "event": event, "transcript": text})


@asynccontextmanager
async def open_flux(pretend_flux, monkeypatch):
    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        flux = FluxSpeechToText("test-model", 0.7, deepgram)
        async with flux.open_stream() as stream:
            yield stream


@pytest.mark.asyncio
async def test_a_question_with_a_pause_is_one_turn(monkeypatch):
    paths = []

    async def pretend_flux(ws):
        paths.append(ws.request.path)
        await ws.send(json.dumps({"type": "Connected"}))
        await ws.send(make_turn_info("Update", ""))
        await ws.send(make_turn_info("StartOfTurn", "My order"))
        await ws.send(make_turn_info("Update", "My order is late."))
        await ws.send(make_turn_info("EndOfTurn", "My order is late. Can you check?"))
        await ws.wait_closed()

    async with open_flux(pretend_flux, monkeypatch) as stream:
        events = stream.listen()
        assert [await anext(events) for _ in range(4)] == [
            FluxEvent(TurnChange.UPDATED, ""),
            FluxEvent(TurnChange.STARTED, "My order"),
            FluxEvent(TurnChange.UPDATED, "My order is late."),
            FluxEvent(TurnChange.ENDED, "My order is late. Can you check?"),
        ]

    [path] = paths
    assert path == (
        "/v2/listen?model=test-model&encoding=linear16&sample_rate=16000"
        "&eot_threshold=0.7"
    )


@pytest.mark.asyncio
async def test_key_terms_are_sent_one_by_one(monkeypatch):
    paths = []

    async def pretend_flux(ws):
        paths.append(ws.request.path)

    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        key_terms = ["Claude Haiku", "Müller & Co"]
        flux = FluxSpeechToText("test-model", 0.7, deepgram, key_terms)
        async with flux.open_stream():
            pass

    [path] = paths
    assert path.endswith("&keyterm=Claude+Haiku&keyterm=M%C3%BCller+%26+Co")


@pytest.mark.asyncio
async def test_sound_is_sent_in_pieces_of_80_ms(monkeypatch):
    sizes = []

    async def pretend_flux(ws):
        sizes.append(len(await ws.recv()))
        sizes.append(len(await ws.recv()))
        await ws.send(make_turn_info("Update", ""))
        await ws.wait_closed()

    async with open_flux(pretend_flux, monkeypatch) as stream:
        for _ in range(9):
            await stream.send_audio(FRAME)
        await anext(stream.listen())
    assert sizes == [2560, 2560]


@pytest.mark.asyncio
async def test_unknown_messages_are_logged_and_skipped(monkeypatch, caplog):
    async def pretend_flux(ws):
        await ws.send(json.dumps({"type": "SomethingNew"}))
        await ws.send(make_turn_info("NewEvent", ""))
        await ws.send(make_turn_info("EndOfTurn", "Hello."))
        await ws.wait_closed()

    async with open_flux(pretend_flux, monkeypatch) as stream:
        event = await anext(stream.listen())
    assert event == FluxEvent(TurnChange.ENDED, "Hello.")
    assert "SomethingNew" in caplog.text
    assert "NewEvent" in caplog.text


@pytest.mark.asyncio
async def test_a_connection_closed_by_flux_is_explained(monkeypatch):
    async def leave(ws):
        await ws.close()

    async with open_flux(leave, monkeypatch) as stream:
        with pytest.raises(ServiceError, match="lost the connection"):
            await anext(stream.listen())


@pytest.mark.asyncio
async def test_an_error_from_flux_is_explained(monkeypatch):
    async def fail(ws):
        await ws.send(json.dumps({"type": "Error", "code": "INTERNAL_SERVER_ERROR"}))
        await ws.wait_closed()

    async with open_flux(fail, monkeypatch) as stream:
        with pytest.raises(ServiceError, match="reported an error"):
            await anext(stream.listen())
