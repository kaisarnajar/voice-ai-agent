import asyncio
import json
import time
import wave
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import websockets

from server.audio import (
    BYTES_PER_SAMPLE,
    FRAME_BYTES,
    FRAME_MS,
    MIC_RATE,
    TTS_BYTES_PER_SECOND,
)
from server.call.page import REPLY_ID_BYTES
from server.call.playback_clock import PlaybackClock

FRAMES_BETWEEN_TURNS = 25  # half a second, like a real person
QUESTION_FILE = Path(__file__).parent / "question.wav"
LONGEST_SILENCE = 60.0  # seconds, the server should end the call long before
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


@dataclass
class Moment:
    seconds: float  # after the greeting had ended
    text: str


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


async def talk(ws, sounds: Sequence[bytes]) -> list[Reply]:
    """Says each thing only when the answer before it has ended."""
    player = Player(ws)
    replies = []
    try:
        for sound in sounds:
            if replies:
                await stay_silent_until(ws, player.end_task)
                await speak(ws, bytes(FRAME_BYTES * FRAMES_BETWEEN_TURNS))
            await speak(ws, sound)
            end_of_question = time.perf_counter()
            reply = read_reply(ws, player, end_of_question)
            replies.append(await stay_silent_until(ws, reply))
        return replies
    finally:
        player.close()


async def hear_greeting(ws) -> None:
    player = Player(ws)
    try:
        await stay_silent_until(ws, read_reply(ws, player, time.perf_counter()))
        await stay_silent_until(ws, player.end_task)
        await speak(ws, bytes(FRAME_BYTES * FRAMES_BETWEEN_TURNS))
    finally:
        player.close()


async def wait_for_end(ws) -> list[Moment]:
    """Says nothing, until the server ends the call."""
    try:
        async with asyncio.timeout(LONGEST_SILENCE):
            return await stay_silent_until(ws, read_moments(ws))
    except TimeoutError:
        raise CallError(
            f"The server did not end the call in {LONGEST_SILENCE:.0f} seconds."
        ) from None


async def read_moments(ws) -> list[Moment]:
    pause_seconds = FRAMES_BETWEEN_TURNS * FRAME_MS / 1000  # already waited
    start_time = time.perf_counter() - pause_seconds
    moments = []
    player = Player(ws)
    try:
        while True:
            data = await ws.recv()
            if isinstance(data, bytes):
                player.add(data)
                continue
            message = json.loads(data)
            await player.follow(message)
            seconds = time.perf_counter() - start_time
            if message["type"] == "sentence":
                moments.append(Moment(seconds, message["text"]))
            if message["type"] == "call_ended":
                moments.append(Moment(seconds, f"The end: {message['reason']}"))
                return moments
            if message["type"] in ("turn_failed", "error"):
                raise CallError(message["message"])
    finally:
        player.close()


async def stay_silent_until(ws, work: Awaitable[Result]) -> Result:
    """A real microphone keeps sending too, and the server waits for silence."""
    silence = asyncio.create_task(stay_silent(ws))
    try:
        return await work
    finally:
        silence.cancel()


async def read_reply(ws, player: "Player", end_of_question: float) -> Reply:
    question = ""
    answer = ""
    delay_ms = None
    while True:
        data = await ws.recv()
        if isinstance(data, bytes):
            if delay_ms is None:
                delay_ms = (time.perf_counter() - end_of_question) * 1000
            player.add(data)
            continue

        message = json.loads(data)
        await player.follow(message)
        if message["type"] == "question":
            question = message["text"]
        if message["type"] == "sentence":
            answer = f"{answer} {message['text']}".strip()
        if message["type"] == "call_ended":
            raise CallError(f"The server ended the call: {message['reason']}")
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
        self.end_task: asyncio.Task | None = None

    def add(self, data: bytes) -> None:
        sound_bytes = len(data) - REPLY_ID_BYTES
        self.clock.add_sound(sound_bytes / TTS_BYTES_PER_SECOND)

    async def follow(self, message: dict) -> None:
        if message["type"] == "audio_start":
            self.reply_id = message["reply_id"]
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
        while self.clock.read() < self.clock.sound_seconds:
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
            await hear_greeting(ws)
            return await action(ws)
    except OSError:
        raise CallError(f"No server at {url}. Start it first.") from None
    except websockets.WebSocketException as error:
        raise CallError(f"The connection broke: {error}") from None
