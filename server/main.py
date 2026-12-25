"""FastAPI app: health check, WebSocket and the static page."""

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from server.messages import HELLO, MessageError, check_frame, parse_text

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="Voice AI Agent")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            data = await ws.receive()
            if data["type"] == "websocket.disconnect":
                break
            try:
                await handle_message(ws, data)
            except MessageError as error:
                await ws.send_json({"type": "error", "message": str(error)})
    except WebSocketDisconnect:
        pass  # The browser left while we were sending.


async def handle_message(ws: WebSocket, data: dict) -> None:
    """Handle one message. Binary is audio, text is JSON."""
    if data.get("bytes") is not None:
        check_frame(data["bytes"])
        return
    message = parse_text(data["text"])
    if message["type"] == "hello":
        await ws.send_json({"type": "ready", "version": HELLO["version"]})
    elif message["type"] == "ping":
        # Send the client's own time back, so it can measure the round trip.
        await ws.send_json({"type": "pong", "t": message["t"]})


# Mounted last so routes above win over the static files.
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
