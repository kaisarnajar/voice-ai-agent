import json

from server.audio import FRAME_BYTES, MIC_RATE

PROTOCOL_VERSION = 22  # raise this when the messages change
LONGEST_TEXT = 500  # characters, as in TextInput.tsx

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

    match message.get("type"):
        case "hello":
            check_hello(message)
        case "ping":
            check_number(message, "t")
        case "playback_done":
            check_reply_id(message)
        case "playback_stopped":
            check_reply_id(message)
            check_number(message, "heard_seconds")
        case "sound_started":
            check_reply_id(message)
            check_number(message, "seconds_from_now")
        case "stop":
            check_number(message, "heard_seconds")
        case "typed_text":
            check_text(message)
            check_number(message, "heard_seconds")
        case "mute":
            check_yes_or_no(message, "is_muted")
        case "start" | "typing":
            pass
        case _:
            raise MessageError("Unknown message type")

    return message


def check_hello(message: dict) -> None:
    for name, accepted in ACCEPTED_FORMAT.items():
        if message.get(name) != accepted:
            raise MessageError(f"hello needs {name} = {accepted}")


def check_number(message: dict, name: str) -> None:
    if not is_number(message.get(name)):
        raise MessageError(f"{message['type']} needs a number in '{name}'")


def is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def check_yes_or_no(message: dict, name: str) -> None:
    if not isinstance(message.get(name), bool):
        raise MessageError(f"{message['type']} needs true or false in '{name}'")


def check_reply_id(message: dict) -> None:
    if type(message.get("reply_id")) is not int:
        raise MessageError(f"{message['type']} needs a whole number in 'reply_id'")


def check_text(message: dict) -> None:
    text = message.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > LONGEST_TEXT:
        raise MessageError(f"{message['type']} needs 1 to {LONGEST_TEXT} characters")


def check_audio_frame(frame: bytes) -> None:
    if len(frame) != FRAME_BYTES:
        raise MessageError(f"Audio frame must be {FRAME_BYTES} bytes, got {len(frame)}")
