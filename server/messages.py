"""Checks for messages that arrive from the browser."""

import json

from server.audio import FRAME_BYTES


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
    if message.get("type") != "ping":
        raise MessageError("Unknown message type")
    if type(message.get("t")) not in (int, float):
        raise MessageError("ping needs a number in 't'")
    return message


def check_frame(frame: bytes) -> None:
    """Raise MessageError if an audio frame has the wrong size."""
    if len(frame) != FRAME_BYTES:
        raise MessageError(f"Audio frame must be {FRAME_BYTES} bytes, got {len(frame)}")
