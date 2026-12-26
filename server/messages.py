"""Checks the messages that arrive from the browser."""

import json

from server.audio import FRAME_BYTES, MIC_RATE

PROTOCOL_VERSION = 5  # raise this when the messages change

SIMPLE_MESSAGES = (
    "start",  # the user starts to talk
    "end_of_speech",  # the user has finished talking
    "playback_done",  # the user has heard the whole answer
)

# The page introduces itself with "hello". These are the values we accept.
ACCEPTED_FORMAT = {
    "version": PROTOCOL_VERSION,
    "encoding": "pcm16",
    "sample_rate": MIC_RATE,
    "channels": 1,
}


class MessageError(Exception):
    """The browser sent something wrong. The text is shown to the user."""


def read_text_message(text: str) -> dict:
    """Turn JSON text into a dict and check it."""
    try:
        message = json.loads(text)
    except (ValueError, RecursionError):  # RecursionError: JSON nested too deeply
        raise MessageError("Message is not valid JSON") from None

    if not isinstance(message, dict):
        raise MessageError("Message must be a JSON object")

    message_type = message.get("type")
    if message_type == "hello":
        check_hello(message)
    elif message_type == "ping":
        check_ping(message)
    elif message_type not in SIMPLE_MESSAGES:  # these need no checks
        raise MessageError("Unknown message type")

    return message


def check_hello(message: dict) -> None:
    for name, accepted in ACCEPTED_FORMAT.items():
        if message.get(name) != accepted:
            raise MessageError(f"hello needs {name} = {accepted}")


def check_ping(message: dict) -> None:
    time = message.get("t")
    is_number = isinstance(time, int | float) and not isinstance(time, bool)
    if not is_number:
        raise MessageError("ping needs a number in 't'")


def check_audio_frame(frame: bytes) -> None:
    if len(frame) != FRAME_BYTES:
        raise MessageError(f"Audio frame must be {FRAME_BYTES} bytes, got {len(frame)}")
