import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.config import load_settings
from server.messages import (
    PROTOCOL_VERSION,
    MessageError,
    check_audio_frame,
    read_text_message,
)
from server.services import create_services
from server.session import ReceivedAudio, Session

STATS_INTERVAL = 1.0  # seconds

# With Uvicorn's logger, our lines appear in the same terminal.
logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.services = create_services(load_settings())
    yield


app = FastAPI(title="Voice AI Agent", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def voice_connection(ws: WebSocket) -> None:
    await ws.accept()
    session = Session(ws, app.state.services)
    received = session.received
    stats_timer = asyncio.create_task(send_stats(ws, received))
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            await handle_message(ws, session, message)
    except WebSocketDisconnect:
        pass
    finally:
        logger.info(
            "Audio received: %d frames, %d bytes", received.frames, received.bytes
        )
        stats_timer.cancel()
        await session.close()
        await asyncio.wait([stats_timer])


async def send_stats(ws: WebSocket, received: ReceivedAudio) -> None:
    try:
        while True:
            await asyncio.sleep(STATS_INTERVAL)
            await ws.send_json(
                {"type": "stats", "frames": received.frames, "bytes": received.bytes}
            )
    except WebSocketDisconnect:
        pass


async def handle_message(ws: WebSocket, session: Session, message: dict) -> None:
    audio = message.get("bytes")
    text = message.get("text")
    try:
        if audio is not None:
            check_audio_frame(audio)
            session.add_audio(audio)
            await session.pause_for_user(audio)
        else:
            await handle_text_message(ws, session, text)
    except MessageError as error:
        await ws.send_json({"type": "error", "message": str(error)})


async def handle_text_message(ws: WebSocket, session: Session, text: str) -> None:
    message = read_text_message(text)

    if message["type"] == "hello":
        await ws.send_json({"type": "ready", "version": PROTOCOL_VERSION})

    if message["type"] == "ping":
        await ws.send_json({"type": "pong", "t": message["t"]})

    if message["type"] == "start":
        session.start()

    if message["type"] == "playback_done":
        await session.finish_playback(message["reply_id"])

    if message["type"] == "playback_stopped":
        session.receive_heard_seconds(message["reply_id"], message["heard_seconds"])

    if message["type"] == "stop":
        await session.stop(message["heard_seconds"])
