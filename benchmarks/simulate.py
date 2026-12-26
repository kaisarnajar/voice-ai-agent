import argparse
import asyncio
import json
import sys
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import websockets

from server.audio import BYTES_PER_SAMPLE, FRAME_BYTES, FRAME_MS, MIC_RATE

SERVER_URL = "ws://localhost:8000/ws"
QUESTION_FILE = Path(__file__).parent / "question.wav"


class CallError(Exception):
    """The call did not work. The text says why."""


@dataclass
class Reply:
    question: str
    answer: str
    delay_ms: float
    marks: dict[str, float]


def read_sound(path: Path) -> bytes:
    try:
        with wave.open(str(path), "rb") as file:
            channels = file.getnchannels()
            sample_bytes = file.getsampwidth()
            rate = file.getframerate()
            sound = file.readframes(file.getnframes())
    except (OSError, EOFError, wave.Error) as error:
        raise CallError(f"Cannot read {path}: {error}") from None

    if (channels, sample_bytes, rate) != (1, BYTES_PER_SAMPLE, MIC_RATE):
        raise CallError(f"{path} must be 16-bit, one channel and {MIC_RATE} Hz.")
    return sound


def split_into_frames(sound: bytes) -> list[bytes]:
    frames = []
    for start in range(0, len(sound), FRAME_BYTES):
        frame = sound[start : start + FRAME_BYTES]
        frames.append(frame.ljust(FRAME_BYTES, b"\0"))  # the last one may be short
    return frames


async def speak(ws, sound: bytes) -> None:
    start_time = time.perf_counter()
    for number, frame in enumerate(split_into_frames(sound), start=1):
        # Counted from the start, so small delays do not add up.
        frame_time = start_time + number * FRAME_MS / 1000
        await asyncio.sleep(frame_time - time.perf_counter())
        await ws.send(frame)


async def stay_silent(ws) -> None:
    while True:
        await speak(ws, bytes(FRAME_BYTES))


async def ask(ws, sound: bytes) -> Reply:
    await speak(ws, sound)
    end_of_question = time.perf_counter()
    # A real microphone keeps sending too, and the server waits for silence.
    silence = asyncio.create_task(stay_silent(ws))
    try:
        return await read_reply(ws, end_of_question)
    finally:
        silence.cancel()


async def read_reply(ws, end_of_question: float) -> Reply:
    question = ""
    answer = ""
    delay_ms = None
    while True:
        data = await ws.recv()
        if isinstance(data, bytes):
            if delay_ms is None:
                delay_ms = (time.perf_counter() - end_of_question) * 1000
            continue

        message = json.loads(data)
        if message["type"] == "question":
            question = message["text"]
        if message["type"] == "sentence":
            answer = f"{answer} {message['text']}".strip()
        if message["type"] == "turn_done":
            return Reply(question, answer, delay_ms, message["marks"])
        if message["type"] in ("turn_failed", "error"):
            raise CallError(message["message"])


async def call(url: str, sound: bytes) -> Reply:
    try:
        async with websockets.connect(url) as ws:
            await ws.send(json.dumps({"type": "start"}))
            return await ask(ws, sound)
    except OSError:
        raise CallError(f"No server at {url}. Start it first.") from None
    except websockets.WebSocketException as error:
        raise CallError(f"The connection broke: {error}") from None


def show(reply: Reply) -> None:
    print(f"Question: {reply.question}")
    print(f"Answer:   {reply.answer}")
    print(f"Delay:    {reply.delay_ms:.0f} ms from the end of the question")
    print("Finished on the server after:")
    for name, milliseconds in reply.marks.items():
        print(f"  {name:<14} {milliseconds:.0f} ms")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the voice server one question.")
    parser.add_argument("file", nargs="?", type=Path, default=QUESTION_FILE)
    parser.add_argument("--url", default=SERVER_URL)
    options = parser.parse_args()

    try:
        reply = asyncio.run(call(options.url, read_sound(options.file)))
    except CallError as error:
        sys.exit(f"The call failed. {error}")
    show(reply)


if __name__ == "__main__":
    main()
