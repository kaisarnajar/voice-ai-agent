import json
import math
from contextlib import asynccontextmanager

import pytest
from local_deepgram import connect_to

from server.errors import ServiceError
from server.hearing.flux import FluxEvent, FluxSpeechToText, TurnChange

FRAME = bytes(640)  # 20 ms


def make_turn_info(event, text):
    return json.dumps({"type": "TurnInfo", "event": event, "transcript": text})


@asynccontextmanager
async def open_flux(pretend_flux, monkeypatch):
    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        flux = FluxSpeechToText("test-model", 0.7, 0.4, deepgram)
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
        "&eot_threshold=0.7&eager_eot_threshold=0.4"
    )


@pytest.mark.asyncio
async def test_a_probable_end_and_a_resumed_turn_are_read(monkeypatch, caplog):
    async def pretend_flux(ws):
        message = json.loads(make_turn_info("EagerEndOfTurn", "I want"))
        words = [{"word": "I", "confidence": 0.9}, {"word": "want", "confidence": 0.8}]
        await ws.send(json.dumps(message | {"words": words}))
        await ws.send(make_turn_info("TurnResumed", "I want to"))
        await ws.wait_closed()

    async with open_flux(pretend_flux, monkeypatch) as stream:
        events = stream.listen()
        assert [await anext(events) for _ in range(2)] == [
            FluxEvent(TurnChange.PROBABLY_ENDED, "I want", [0.9, 0.8]),
            FluxEvent(TurnChange.RESUMED, "I want to"),
        ]
    assert caplog.text == ""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (
            [
                {"word": "Cancel", "confidence": 0.9951, "start": 0.0, "end": 0.4},
                {"word": "it.", "confidence": 0.6733, "start": 0.4, "end": 0.7},
            ],
            [1.0, 0.67],
        ),
        ([{"word": "Hi"}, {"confidence": 0.5}], [None, 0.5]),
        ([{"confidence": value} for value in (None, "high", 7, math.nan)], [None] * 4),
        (["Hi", None], [None, None]),
        (None, []),
        (5, []),
    ],
)
async def test_the_confidence_of_each_word(monkeypatch, words, expected):
    async def pretend_flux(ws):
        message = json.loads(make_turn_info("EndOfTurn", "Cancel it."))
        await ws.send(json.dumps(message | {"words": words}))
        await ws.wait_closed()

    async with open_flux(pretend_flux, monkeypatch) as stream:
        event = await anext(stream.listen())
    assert event == FluxEvent(TurnChange.ENDED, "Cancel it.", expected)


@pytest.mark.asyncio
async def test_key_terms_are_sent_one_by_one(monkeypatch):
    paths = []

    async def pretend_flux(ws):
        paths.append(ws.request.path)

    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        key_terms = ["Claude Haiku", "Müller & Co"]
        flux = FluxSpeechToText("test-model", 0.7, 0.4, deepgram, key_terms)
        async with flux.open_stream():
            pass

    [path] = paths
    assert "&keyterm=Claude+Haiku&keyterm=M%C3%BCller+%26+Co" in path


@pytest.mark.asyncio
async def test_without_an_eager_threshold_flux_does_not_get_one(monkeypatch):
    paths = []

    async def pretend_flux(ws):
        paths.append(ws.request.path)

    async with connect_to(pretend_flux, monkeypatch) as deepgram:
        flux = FluxSpeechToText("test-model", 0.7, None, deepgram)
        async with flux.open_stream():
            pass
    assert paths[0].endswith("&eot_threshold=0.7")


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
