import pytest
from fastapi.testclient import TestClient

from server.main import app

client = TestClient(app)

NO_SOUND_START = "sound_started needs a number in 'seconds_from_now'"
NO_REPLY_ID = "playback_done needs a whole number in 'reply_id'"
NO_HEARD_SECONDS = "stop needs a number in 'heard_seconds'"
STOPPED_NO_REPLY_ID = "playback_stopped needs a whole number in 'reply_id'"
STOPPED_NO_HEARD_SECONDS = "playback_stopped needs a number in 'heard_seconds'"
NO_IS_MUTED = "mute needs true or false in 'is_muted'"
NO_TEXT = "typed_text needs 1 to 500 characters"
TYPED_NO_HEARD_SECONDS = "typed_text needs a number in 'heard_seconds'"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("not json", "Message is not valid JSON"),
        ("[" * 200_000, "Message is not valid JSON"),
        ("[1, 2]", "Message must be a JSON object"),
        ("{}", "Unknown message type"),
        ('{"type": "dance"}', "Unknown message type"),
        ('{"type": ["ping"]}', "Unknown message type"),
        ('{"type": "ping"}', "ping needs a number in 't'"),
        ('{"type": "ping", "t": "now"}', "ping needs a number in 't'"),
        ('{"type": "stop"}', NO_HEARD_SECONDS),
        ('{"type": "stop", "heard_seconds": "1"}', NO_HEARD_SECONDS),
        ('{"type": "playback_stopped", "heard_seconds": 1}', STOPPED_NO_REPLY_ID),
        ('{"type": "playback_stopped", "reply_id": 1}', STOPPED_NO_HEARD_SECONDS),
        ('{"type": "playback_done"}', NO_REPLY_ID),
        ('{"type": "sound_started", "reply_id": 1}', NO_SOUND_START),
        ('{"type": "playback_done", "reply_id": "1"}', NO_REPLY_ID),
        ('{"type": "playback_done", "reply_id": true}', NO_REPLY_ID),
        ('{"type": "mute", "is_muted": 1}', NO_IS_MUTED),
        ('{"type": "typed_text", "text": 5}', NO_TEXT),
        ('{"type": "typed_text", "text": "  "}', NO_TEXT),
        ('{"type": "typed_text", "text": "%s"}' % ("a" * 501), NO_TEXT),
        ('{"type": "typed_text", "text": "Hi"}', TYPED_NO_HEARD_SECONDS),
    ],
)
def test_bad_text_gets_an_error_and_connection_stays_open(text, error):
    with client.websocket_connect("/ws") as ws:
        ws.send_text(text)
        assert ws.receive_json() == {"type": "error", "message": error}
        assert_still_open(ws)


def test_start_and_stop_are_accepted():
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        assert_still_open(ws)

        ws.send_json({"type": "stop", "heard_seconds": 1.5})
        assert ws.receive_json() == {"type": "state", "state": "listening"}
        assert_still_open(ws)


@pytest.mark.parametrize("size", [0, 639, 641])
def test_wrong_frame_size_gets_an_error_and_connection_stays_open(size):
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(bytes(size))
        reply = ws.receive_json()
        assert reply["type"] == "error"
        assert f"got {size}" in reply["message"]
        assert_still_open(ws)


def test_correct_frame_gets_no_error():
    with client.websocket_connect("/ws") as ws:
        ws.send_bytes(bytes(640))
        assert_still_open(ws)


def assert_still_open(ws):
    ws.send_json({"type": "ping", "t": 1})
    assert ws.receive_json() == {"type": "pong", "t": 1}
