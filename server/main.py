"""The voice server. The page itself is the Next.js app in web/."""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.messages import (
    PROTOCOL_VERSION,
    MessageError,
    check_audio_frame,
    read_text_message,
)

app = FastAPI(title="Voice AI Agent")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def voice_connection(ws: WebSocket) -> None:
    """One open connection to one browser."""
    await ws.accept()
    try:
        while True:
            message = await ws.receive()
            if message["type"] == "websocket.disconnect":
                break
            await handle_message(ws, message)
    except WebSocketDisconnect:
        pass  # the browser left while we were sending


async def handle_message(ws: WebSocket, message: dict) -> None:
    """Handle one message. If it is wrong, say so and keep the connection open."""
    audio = message.get("bytes")
    text = message.get("text")
    try:
        if audio is not None:
            check_audio_frame(audio)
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
