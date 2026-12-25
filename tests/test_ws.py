"""Tests for the WebSocket endpoint."""

from fastapi.testclient import TestClient

from server.main import app

client = TestClient(app)


def test_ping_returns_pong_with_same_time():
    with client.websocket_connect("/ws") as ws:
        for t in (123.5, 456):
            ws.send_json({"type": "ping", "t": t})
            assert ws.receive_json() == {"type": "pong", "t": t}
