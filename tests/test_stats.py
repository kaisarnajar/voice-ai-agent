"""Tests for the stats that the server sends once per second."""

import pytest
from fastapi.testclient import TestClient

from server import main
from server.audio import FRAME_BYTES

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def fast_timer(monkeypatch):
    """Do not wait a full second in the tests."""
    monkeypatch.setattr(main, "STATS_INTERVAL", 0.02)


def test_stats_keep_coming_without_any_audio():
    with client.websocket_connect("/ws") as ws:
        for _ in range(3):
            assert ws.receive_json() == {"type": "stats", "frames": 0, "bytes": 0}


def test_stats_count_the_audio():
    with client.websocket_connect("/ws") as ws:
        for _ in range(5):
            ws.send_bytes(bytes(FRAME_BYTES))

        # The first messages may be sent before all 5 frames have arrived.
        stats = ws.receive_json()
        while stats["frames"] < 5:
            stats = ws.receive_json()

        assert stats == {"type": "stats", "frames": 5, "bytes": 3200}


def test_each_connection_has_its_own_count():
    with (
        client.websocket_connect("/ws") as talking,
        client.websocket_connect("/ws") as silent,
    ):
        talking.send_bytes(bytes(FRAME_BYTES))
        while talking.receive_json()["frames"] < 1:
            pass
        silent.send_json({"type": "ping", "t": 1})
        while silent.receive_json()["type"] != "pong":
            pass
        assert silent.receive_json()["frames"] == 0
