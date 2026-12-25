"""The voice server. The page itself is the Next.js app in web/."""

import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.audio import TTS_RATE
from server.config import load_settings
from server.errors import ServiceError
from server.messages import (
    PROTOCOL_VERSION,
    MessageError,
    check_audio_frame,
    read_text_message,
)
from server.pipeline import Conversation
from server.recorder import Recorder
from server.services import create_services

STATS_INTERVAL = 1.0  # seconds between two stats messages

# Uvicorn runs our server. Using its logger shows our lines in the same terminal.
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts. It stops here if a key is missing."""
    app.state.services = create_services(load_settings())
    yield


app = FastAPI(title="Voice AI Agent", lifespan=lifespan)


@dataclass
class ReceivedAudio:
    """Counts the microphone sound we got on one connection."""

    frames: int = 0
    bytes: int = 0

    def add(self, frame: bytes) -> None:
        self.frames += 1
        self.bytes += len(frame)


@dataclass
class Connection:
    """Everything that belongs to one open connection to one browser."""

    ws: WebSocket
    conversation: Conversation
    received: ReceivedAudio = field(default_factory=ReceivedAudio)
    recorder: Recorder = field(default_factory=Recorder)
    turn_task: asyncio.Task | None = None

    def is_turn_running(self) -> bool:
        return self.turn_task is not None and not self.turn_task.done()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def voice_connection(ws: WebSocket) -> None:
    await ws.accept()
    connection = Connection(ws, Conversation(app.state.services))
    # The timer runs on its own, next to the loop below that waits for messages.
    stats_timer = asyncio.create_task(send_stats(connection))
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            await handle_message(connection, message)
    except WebSocketDisconnect:
        pass  # the browser left while we were sending
    finally:
        stats_timer.cancel()
        if connection.turn_task:
            connection.turn_task.cancel()  # nobody is there to hear the answer
    received = connection.received
    logger.info("Audio received: %d frames, %d bytes", received.frames, received.bytes)


async def send_stats(connection: Connection) -> None:
    """Tell the page again and again how much sound has arrived so far."""
    received = connection.received
    try:
        while True:
            await asyncio.sleep(STATS_INTERVAL)
            await connection.ws.send_json(
                {"type": "stats", "frames": received.frames, "bytes": received.bytes}
            )
    except WebSocketDisconnect:
        pass  # the browser left while we were sending


async def handle_message(connection: Connection, message: dict) -> None:
    """Handle one message. If it is wrong, say so and keep the connection open."""
    audio = message.get("bytes")
    text = message.get("text")
    try:
        if audio is not None:
            check_audio_frame(audio)
            connection.received.add(audio)
            connection.recorder.add(audio)
        else:
            await answer_text_message(connection, text)
    except MessageError as error:
        await connection.ws.send_json({"type": "error", "message": str(error)})


async def answer_text_message(connection: Connection, text: str) -> None:
    message = read_text_message(text)
    ws = connection.ws

    if message["type"] == "hello":
        await ws.send_json({"type": "ready", "version": PROTOCOL_VERSION})

    if message["type"] == "ping":
        # Return the browser's own time, so it can measure the round trip.
        await ws.send_json({"type": "pong", "t": message["t"]})

    if message["type"] == "start":
        start_recording(connection)

    if message["type"] == "end_of_speech":
        start_turn(connection)


def start_recording(connection: Connection) -> None:
    if connection.is_turn_running():
        raise MessageError("Wait until the agent has answered")
    connection.recorder.start()


def start_turn(connection: Connection) -> None:
    if not connection.recorder.is_recording:
        raise MessageError("end_of_speech needs a start before it")
    audio = connection.recorder.finish()
    # The turn takes seconds. As a task, it does not block other messages.
    connection.turn_task = asyncio.create_task(run_turn(connection, audio))


async def run_turn(connection: Connection, audio: bytes) -> None:
    """Run one turn and send the result. Every failure is logged and shown."""
    try:
        await send_answer(connection, audio)
    except WebSocketDisconnect:
        pass  # the browser left while we were sending
    except ServiceError as error:
        logger.warning("Turn failed: %s", error)
        await send_turn_failed(connection.ws, str(error))
    except Exception:
        # A mistake in our own code. The user gets no details, but we do.
        logger.exception("Turn failed")
        await send_turn_failed(connection.ws, "Something went wrong on the server.")


async def send_answer(connection: Connection, audio: bytes) -> None:
    turn = await connection.conversation.run_turn(audio)
    ws = connection.ws
    await ws.send_json(
        {
            "type": "audio_start",
            "question": turn.question,
            "answer": turn.answer,
            "sample_rate": TTS_RATE,
        }
    )
    await ws.send_bytes(turn.sound)
    await ws.send_json({"type": "turn_done", "marks": turn.trace.marks})


async def send_turn_failed(ws: WebSocket, message: str) -> None:
    try:
        await ws.send_json({"type": "turn_failed", "message": message})
    except WebSocketDisconnect:
        pass  # the browser left before we could tell it
