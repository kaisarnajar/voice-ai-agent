import logging

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from server.audio import FRAME_BYTES
from server.main import app

client = TestClient(app)


def test_ping_returns_pong_with_same_time():
    with client.websocket_connect("/ws") as ws:
        for t in (123.5, 456):
            ws.send_json({"type": "ping", "t": t})
            assert ws.receive_json() == {"type": "pong", "t": t}


HELLO = {
    "type": "hello",
    "version": 21,
    "encoding": "pcm16",
    "sample_rate": 16000,
    "channels": 1,
}


def test_correct_hello_gets_ready():
    with client.websocket_connect("/ws") as ws:
        ws.send_json(HELLO)
        assert ws.receive_json() == {"type": "ready", "version": 21}


@pytest.mark.parametrize(
    ("name", "wrong_value", "accepted"),
    [
        ("sample_rate", 48000, 16000),
        ("encoding", "opus", "pcm16"),
        ("channels", 2, 1),
        ("version", 99, 21),
        ("version", None, 21),
    ],
)
def test_wrong_hello_is_refused(name, wrong_value, accepted):
    with client.websocket_connect("/ws") as ws:
        wrong_hello = {**HELLO, name: wrong_value}
        ws.send_json(wrong_hello)
        error = f"hello needs {name} = {accepted}"
        assert ws.receive_json() == {"type": "error", "message": error}


def test_server_counts_only_correct_frames(caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    correct_frame = bytes(FRAME_BYTES)
    short_frame = bytes(100)

    with client.websocket_connect("/ws") as ws:
        ws.send_json(HELLO)
        assert ws.receive_json()["type"] == "ready"

        for _ in range(50):
            ws.send_bytes(correct_frame)
        ws.send_bytes(short_frame)
        assert ws.receive_json()["type"] == "error"

    assert "Audio received: 50 frames, 32000 bytes" in caplog.text


def test_only_our_own_page_may_connect():
    ours = {"Origin": "http://localhost:3000"}
    with client.websocket_connect("/ws", headers=ours) as ws:
        ws.send_json(HELLO)
        assert ws.receive_json()["type"] == "ready"

    other = {"Origin": "https://example.com"}
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/ws", headers=other),
    ):
        pass
