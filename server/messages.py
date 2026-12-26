import json

from server.audio import FRAME_BYTES, MIC_RATE

PROTOCOL_VERSION = 12  # raise this when the messages change

SIMPLE_MESSAGES = ("start", "stop")

ACCEPTED_FORMAT = {
    "version": PROTOCOL_VERSION,
    "encoding": "pcm16",
    "sample_rate": MIC_RATE,
    "channels": 1,
}


class MessageError(Exception):
    """The browser sent something wrong. The text is shown to the user."""


def read_text_message(text: str) -> dict:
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
    elif message_type == "playback_done":
        check_playback_done(message)
    elif message_type not in SIMPLE_MESSAGES:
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


def check_playback_done(message: dict) -> None:
    if type(message.get("reply_id")) is not int:
        raise MessageError("playback_done needs a whole number in 'reply_id'")


def check_audio_frame(frame: bytes) -> None:
    if len(frame) != FRAME_BYTES:
        raise MessageError(f"Audio frame must be {FRAME_BYTES} bytes, got {len(frame)}")
