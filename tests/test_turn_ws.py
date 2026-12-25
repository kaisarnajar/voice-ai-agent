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


def test_a_turn_sends_the_text_the_sound_and_the_times():
    with client.websocket_connect("/ws") as ws:
        talk(ws)
        assert ws.receive_json() == {
            "type": "audio_start",
            "question": "Hello?",
            "answer": "Answer to: Hello?",
            "sample_rate": 24000,
        }
        assert ws.receive_bytes() == bytes([1, 2, 3, 4])
        done = ws.receive_json()
        assert done["type"] == "turn_done"
        assert list(done["marks"]) == ["stt_done", "llm_done", "tts_done"]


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
        assert ws.receive_json() == {"type": "turn_failed", "message": message}
        assert "Turn failed" in caplog.text

        stand_in.speak_error = None
        talk(ws)
        assert ws.receive_json()["type"] == "audio_start"


def test_no_sound_at_all_is_explained():
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        ws.send_json({"type": "end_of_speech"})
        reply = ws.receive_json()
        assert reply["type"] == "turn_failed"
        assert "did not hear anything" in reply["message"]


def test_finishing_without_starting_is_an_error():
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "end_of_speech"})
        assert ws.receive_json()["message"] == "end_of_speech needs a start before it"


def test_the_connection_keeps_working_during_a_turn(stand_in, monkeypatch):
    async def never_answer(messages):
        await asyncio.sleep(60)

    monkeypatch.setattr(stand_in, "reply", never_answer)
    with client.websocket_connect("/ws") as ws:
        talk(ws)
        ws.send_json({"type": "ping", "t": 1})
        assert ws.receive_json() == {"type": "pong", "t": 1}
        ws.send_json({"type": "start"})
        assert ws.receive_json()["message"] == "Wait until the agent has answered"

    # The browser left, so the turn was stopped, and still saved.
    [line] = Path("traces.jsonl").read_text().splitlines()
    assert json.loads(line)["status"] == "error"


def test_the_server_does_not_start_without_keys(monkeypatch):
    monkeypatch.setattr("server.config.load_dotenv", lambda: None)
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"), TestClient(app):
        pass
