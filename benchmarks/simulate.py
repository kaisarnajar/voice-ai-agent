"""A simulated caller. It asks the server one question, without a microphone.

Start the server first. Then run this from the main folder:

    python -m benchmarks.simulate
    python -m benchmarks.simulate my_question.wav
"""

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
    """The call did not work. The message says why."""


@dataclass
class Reply:
    question: str  # what the server understood
    answer: str
    delay_ms: float  # from the end of the question to the start of the answer
    marks: dict[str, float]  # when each step finished on the server


def read_sound(path: Path) -> bytes:
    """Read a WAV file. It must have the same format as our microphone sound."""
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
    """Cut the sound into 20 ms frames, like the browser does."""
    frames = []
    for start in range(0, len(sound), FRAME_BYTES):
        frame = sound[start : start + FRAME_BYTES]
        # The last frame may be too short. Fill it up with silence.
        frames.append(frame.ljust(FRAME_BYTES, b"\0"))
    return frames


async def speak(ws, sound: bytes) -> None:
    """Send the sound at the speed of a real voice."""
    start_time = time.perf_counter()
    for number, frame in enumerate(split_into_frames(sound), start=1):
        # A microphone has a frame only after those 20 ms have passed. We count
        # from the start, so small delays do not add up.
        frame_time = start_time + number * FRAME_MS / 1000
        await asyncio.sleep(frame_time - time.perf_counter())
        await ws.send(frame)


async def ask(ws, sound: bytes) -> Reply:
    """Ask one question, and measure how long we wait for the voice."""
    await ws.send(json.dumps({"type": "start"}))
    await speak(ws, sound)
    await ws.send(json.dumps({"type": "end_of_speech"}))
    end_of_question = time.perf_counter()

    question = ""
    answer = ""
    delay_ms = None  # until the first piece of sound arrives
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
    """Connect to the server, ask the question and hang up."""
    try:
        async with websockets.connect(url) as ws:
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
        print(f"  {name:<11} {milliseconds:.0f} ms")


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
