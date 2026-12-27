import argparse
import asyncio
import json
import sys
import time
import wave
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import websockets

from server.audio import BYTES_PER_SAMPLE, FRAME_BYTES, FRAME_MS, MIC_RATE
from server.page import REPLY_ID_BYTES
from server.playback_clock import PlaybackClock
from server.tts import BYTES_PER_SECOND

SERVER_URL = "ws://localhost:8000/ws"
QUESTION_FILE = Path(__file__).parent / "question.wav"
Result = TypeVar("Result")


class CallError(Exception):
    """The call did not work. The text says why."""


@dataclass
class Reply:
    question: str
    answer: str
    delay_ms: float
    marks: dict[str, float]


@dataclass
class Overlap:
    paused_after_ms: float | None = None  # None: it did not pause
    stopped_after_ms: float | None = None  # None: it finished its answer
    next_question: str = ""
    next_answer: str = ""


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


class Player:
    """Does what the page does with the agent's voice, but without any sound."""

    def __init__(self, ws):
        self.ws = ws
        self.clock = PlaybackClock()
        self.has_started = asyncio.Event()
        self.reply_id = 0
        self.sound_seconds = 0.0
        self.end_task: asyncio.Task | None = None

    def add(self, data: bytes) -> None:
        self.sound_seconds += (len(data) - REPLY_ID_BYTES) / BYTES_PER_SECOND

    async def follow(self, message: dict) -> None:
        if message["type"] == "audio_start":
            self.reply_id = message["reply_id"]
            self.sound_seconds = 0.0
            self.clock.start()
            self.has_started.set()
        if message["type"] == "pause":
            self.clock.pause()
        if message["type"] == "resume":
            self.clock.resume()
        if message["type"] == "stop_playback":
            self.close()
            await self.send("playback_stopped", heard_seconds=self.clock.read())
        if message["type"] == "turn_done":
            self.end_task = asyncio.create_task(self.wait_for_end())

    async def wait_for_end(self) -> None:
        while self.clock.read() < self.sound_seconds:
            await asyncio.sleep(FRAME_MS / 1000)
        await self.send("playback_done")

    async def send(self, message_type: str, **fields) -> None:
        message = {"type": message_type, "reply_id": self.reply_id, **fields}
        await self.ws.send(json.dumps(message))

    def close(self) -> None:
        if self.end_task:
            self.end_task.cancel()


class Interrupter:
    """Asks a question, and then speaks over the answer."""

    def __init__(self, ws, question: bytes, words: bytes, wait_seconds: float):
        self.ws = ws
        self.question = question
        self.words = words
        self.wait_seconds = wait_seconds
        self.player = Player(ws)
        self.words_started_at: float | None = None
        self.result = Overlap()

    async def run(self) -> Overlap:
        microphone = asyncio.create_task(self.use_microphone())
        try:
            await self.read_until_quiet()
            return self.result
        finally:
            microphone.cancel()
            self.player.close()

    async def use_microphone(self) -> None:
        await speak(self.ws, self.question)
        silence = asyncio.create_task(stay_silent(self.ws))
        try:
            await self.player.has_started.wait()
            await asyncio.sleep(self.wait_seconds)
        finally:
            silence.cancel()
        self.words_started_at = time.perf_counter()
        await speak(self.ws, self.words)
        await stay_silent(self.ws)

    async def read_until_quiet(self) -> None:
        while True:
            data = await self.ws.recv()
            if isinstance(data, bytes):
                self.player.add(data)
                continue

            message = json.loads(data)
            if message["type"] in ("turn_failed", "error"):
                raise CallError(message["message"])
            await self.player.follow(message)
            if self.words_started_at is not None:
                self.note(message)
            if self.is_over(message):
                return

    def note(self, message: dict) -> None:
        ms_since_words = (time.perf_counter() - self.words_started_at) * 1000
        if message["type"] == "pause" and self.result.paused_after_ms is None:
            self.result.paused_after_ms = ms_since_words
        if message["type"] == "stop_playback":
            self.result.stopped_after_ms = ms_since_words
        if message["type"] == "question":
            self.result.next_question = message["text"]
        if message["type"] == "sentence" and self.result.next_question:
            answer = f"{self.result.next_answer} {message['text']}"
            self.result.next_answer = answer.strip()

    def is_over(self, message: dict) -> bool:
        if message["type"] == "turn_done":
            return self.result.next_question != ""
        is_listening = message.get("state") == "listening"
        if not is_listening or not self.player.has_started.is_set():
            return False
        if self.words_started_at is None:
            raise CallError(
                "The answer was over before we spoke. Use a smaller --after."
            )
        return True


async def call(url: str, action: Callable[[Any], Awaitable[Result]]) -> Result:
    try:
        async with websockets.connect(url) as ws:
            await ws.send(json.dumps({"type": "start"}))
            return await action(ws)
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


def show_overlap(result: Overlap) -> None:
    if result.paused_after_ms is not None:
        print(f"Paused:   {result.paused_after_ms:.0f} ms after we started to speak")
    if result.stopped_after_ms is None:
        print("Stopped:  no, the agent finished its answer")
    else:
        print(f"Stopped:  {result.stopped_after_ms:.0f} ms after we started to speak")
    if result.next_question:
        print(f"Question: {result.next_question}")
        print(f"Answer:   {result.next_answer}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the voice server one question.")
    parser.add_argument("file", nargs="?", type=Path, default=QUESTION_FILE)
    parser.add_argument("--url", default=SERVER_URL)
    parser.add_argument("--over", type=Path, help="speak this file over the answer")
    parser.add_argument(
        "--after", type=float, default=2.0, help="seconds of the answer to wait first"
    )
    options = parser.parse_args()

    try:
        question = read_sound(options.file)
        if options.over is None:
            show(asyncio.run(call(options.url, lambda ws: ask(ws, question))))
        else:
            words = read_sound(options.over)
            result = asyncio.run(
                call(
                    options.url,
                    lambda ws: Interrupter(ws, question, words, options.after).run(),
                )
            )
            show_overlap(result)
    except CallError as error:
        sys.exit(f"The call failed. {error}")


if __name__ == "__main__":
    main()
