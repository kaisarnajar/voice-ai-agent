"""Tests for a whole turn over the WebSocket."""

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.errors import ServiceError
from server.main import app

client = TestClient(app)
FRAME = bytes(640)


def talk(ws):
    ws.send_json({"type": "start"})
    ws.send_bytes(FRAME)
    ws.send_json({"type": "end_of_speech"})


def receive(ws):
    """The next message, without the live text. test_live_stt.py tests that."""
    while True:
        message = ws.receive_json()
        if message["type"] != "live_text":
            return message


def test_a_turn_sends_the_text_the_sound_and_the_times():
    with client.websocket_connect("/ws") as ws:
        talk(ws)
        assert receive(ws) == {"type": "question", "text": "Hello?"}
        assert receive(ws) == {"type": "sentence", "text": "Answer to: Hello?"}
        start = receive(ws)
        assert start["type"] == "audio_start"
        assert start["sample_rate"] == 24000
        assert "first_audio" in start["marks"]
        assert ws.receive_bytes() == b"Answer to: Hello?"
        done = receive(ws)
        assert done["type"] == "turn_done"
        assert "tts_done" in done["marks"]


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        (ServiceError("Deepgram took too long."), "Deepgram took too long."),
        (KeyError("secret detail"), "Something went wrong on the server."),
    ],
)
def test_a_failed_turn_is_shown_and_the_next_one_works(
    stand_in, caplog, problem, message
):
    stand_in.speak_error = problem
    with client.websocket_connect("/ws") as ws:
        talk(ws)
        assert receive(ws)["type"] == "question"
        assert receive(ws)["type"] == "sentence"
        assert receive(ws) == {"type": "turn_failed", "message": message}
        assert "Turn failed" in caplog.text

        stand_in.speak_error = None
        talk(ws)
        received = [receive(ws)["type"] for _ in range(3)]
        assert received == ["question", "sentence", "audio_start"]


def test_no_sound_at_all_is_explained(stand_in):
    stand_in.question = ""
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        ws.send_json({"type": "end_of_speech"})
        reply = receive(ws)
        assert reply["type"] == "turn_failed"
        assert "did not hear anything" in reply["message"]


def test_finishing_without_starting_is_an_error():
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "end_of_speech"})
        assert receive(ws)["message"] == "end_of_speech needs a start before it"


def test_talking_again_stops_the_answer(stand_in, monkeypatch):
    normal_reply = stand_in.stream_reply

    async def never_finish(messages):
        yield "One. "
        await asyncio.sleep(60)

    with client.websocket_connect("/ws") as ws:
        monkeypatch.setattr(stand_in, "stream_reply", never_finish)
        talk(ws)
        received = [receive(ws)["type"] for _ in range(3)]
        assert received == ["question", "sentence", "audio_start"]
        assert ws.receive_bytes() == b"One."

        # The connection keeps working during a turn.
        ws.send_json({"type": "ping", "t": 1})
        assert receive(ws) == {"type": "pong", "t": 1}

        monkeypatch.setattr(stand_in, "stream_reply", normal_reply)
        talk(ws)
        received = [receive(ws)["type"] for _ in range(3)]
        assert received == ["question", "sentence", "audio_start"]
        assert ws.receive_bytes() == b"Answer to: Hello?"
        assert receive(ws)["type"] == "turn_done"

    lines = Path("traces.jsonl").read_text().splitlines()
    assert [json.loads(line)["status"] for line in lines] == ["stopped", "done"]


def test_the_turn_stops_when_the_browser_leaves(stand_in, monkeypatch):
    async def never_answer(messages):
        await asyncio.sleep(60)
        yield "Too late."

    monkeypatch.setattr(stand_in, "stream_reply", never_answer)
    with client.websocket_connect("/ws") as ws:
        talk(ws)
        assert receive(ws)["type"] == "question"

    [line] = Path("traces.jsonl").read_text().splitlines()
    assert json.loads(line)["status"] == "stopped"


def test_the_server_does_not_start_without_keys(monkeypatch):
    monkeypatch.setattr("server.config.load_dotenv", lambda: None)
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"), TestClient(app):
        pass
