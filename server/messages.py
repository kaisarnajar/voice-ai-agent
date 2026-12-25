"""Checks for messages that arrive from the browser."""

import json

from server.audio import FRAME_BYTES, MIC_RATE

# What the page must send in "hello". Raise the version when the messages change.
HELLO = {"version": 1, "encoding": "pcm16", "sample_rate": MIC_RATE, "channels": 1}


class MessageError(Exception):
    """A bad message. The text is safe to show to the user."""


def parse_text(text: str) -> dict:
    """Turn a text message into a dict, or raise MessageError."""
    try:
        message = json.loads(text)
    except (ValueError, RecursionError):
        raise MessageError("Message is not valid JSON") from None
    if not isinstance(message, dict):
        raise MessageError("Message must be a JSON object")
    kind = message.get("type")
    if kind == "hello":
        check_hello(message)
    elif kind == "ping":
        if type(message.get("t")) not in (int, float):
            raise MessageError("ping needs a number in 't'")
    else:
        raise MessageError("Unknown message type")
    return message


def check_hello(message: dict) -> None:
    """Raise MessageError if the page uses a format we do not support."""
    for name, expected in HELLO.items():
        if message.get(name) != expected:
            raise MessageError(f"hello needs {name} = {expected}")


def check_frame(frame: bytes) -> None:
    """Raise MessageError if an audio frame has the wrong size."""
    if len(frame) != FRAME_BYTES:
        raise MessageError(f"Audio frame must be {FRAME_BYTES} bytes, got {len(frame)}")
