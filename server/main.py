"""The voice server. The page itself is the Next.js app in web/."""

import asyncio
import logging
from dataclasses import dataclass

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.messages import (
    PROTOCOL_VERSION,
    MessageError,
    check_audio_frame,
    read_text_message,
)

app = FastAPI(title="Voice AI Agent")

STATS_INTERVAL = 1.0  # seconds between two stats messages

# Uvicorn runs our server. Using its logger shows our lines in the same terminal.
logger = logging.getLogger("uvicorn.error")


@dataclass
class ReceivedAudio:
    """Counts the microphone sound we got on one connection."""

    frames: int = 0
    bytes: int = 0

    def add(self, frame: bytes) -> None:
        self.frames += 1
        self.bytes += len(frame)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def voice_connection(ws: WebSocket) -> None:
    """One open connection to one browser."""
    await ws.accept()
    received = ReceivedAudio()
    # The timer runs on its own, next to the loop below that waits for messages.
    stats_timer = asyncio.create_task(send_stats(ws, received))
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            await handle_message(ws, message, received)
    except WebSocketDisconnect:
        pass  # the browser left while we were sending
    finally:
        stats_timer.cancel()
    logger.info("Audio received: %d frames, %d bytes", received.frames, received.bytes)


async def send_stats(ws: WebSocket, received: ReceivedAudio) -> None:
    """Tell the page again and again how much sound has arrived so far."""
    try:
        while True:
            await asyncio.sleep(STATS_INTERVAL)
            await ws.send_json(
                {"type": "stats", "frames": received.frames, "bytes": received.bytes}
            )
    except WebSocketDisconnect:
        pass  # the browser left while we were sending


async def handle_message(ws: WebSocket, message: dict, received: ReceivedAudio) -> None:
    """Handle one message. If it is wrong, say so and keep the connection open."""
    audio = message.get("bytes")
    text = message.get("text")
    try:
        if audio is not None:
            check_audio_frame(audio)
            received.add(audio)
        else:
            await answer_text_message(ws, text)
    except MessageError as error:
        await ws.send_json({"type": "error", "message": str(error)})


async def answer_text_message(ws: WebSocket, text: str) -> None:
    message = read_text_message(text)

    if message["type"] == "hello":
        await ws.send_json({"type": "ready", "version": PROTOCOL_VERSION})

    if message["type"] == "ping":
        # Return the browser's own time, so it can measure the round trip.
        await ws.send_json({"type": "pong", "t": message["t"]})
