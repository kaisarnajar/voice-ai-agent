import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.call.messages import (
    PROTOCOL_VERSION,
    MessageError,
    check_audio_frame,
    read_text_message,
)
from server.call.session import ReceivedAudio, Session
from server.config import load_settings
from server.log import logger
from server.records.calls import CALL_FOLDER
from server.services import create_services

STATS_INTERVAL = 1.0  # seconds


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    app.state.allowed_pages = settings.allowed_pages
    app.state.services = create_services(settings)
    app.state.services.limits.add_saved_calls(CALL_FOLDER)
    canned_audio = app.state.services.canned_audio
    clips_task = asyncio.create_task(canned_audio.make_missing_clips())
    yield
    clips_task.cancel()
    await asyncio.wait([clips_task])


app = FastAPI(title="Voice AI Agent", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def voice_connection(ws: WebSocket) -> None:
    # Otherwise, any website that the user visits could talk to this server.
    page = ws.headers.get("origin")
    if page is not None and page not in app.state.allowed_pages:
        logger.warning("Refused a connection from %s", page)
        await ws.close()
        return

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
            await session.talk_over.add_audio(audio)
        else:
            await handle_text_message(ws, session, text)
    except MessageError as error:
        await ws.send_json({"type": "error", "message": str(error)})


async def handle_text_message(ws: WebSocket, session: Session, text: str) -> None:
    message = read_text_message(text)
    match message["type"]:
        case "hello":
            await ws.send_json({"type": "ready", "version": PROTOCOL_VERSION})
        case "ping":
            await ws.send_json({"type": "pong", "t": message["t"]})
        case "start":
            if refusal := session.call_log.find_refusal():
                logger.warning("Refused a call: %s", refusal)
                await session.page.show_call_end(refusal)
                return
            session.start()
            await session.greet()
        case "sound_started":
            session.note_sound_start(message["reply_id"], message["seconds_from_now"])
        case "playback_done":
            await session.finish_playback(message["reply_id"])
        case "playback_stopped":
            session.receive_heard_seconds(message["reply_id"], message["heard_seconds"])
        case "mute":
            session.set_muted(message["is_muted"])
        case "typing":
            session.wait_for_typing()
        case "typed_text":
            await session.answer_typed_text(message["text"], message["heard_seconds"])
        case "stop":
            await session.stop(message["heard_seconds"])
