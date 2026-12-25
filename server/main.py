"""FastAPI app: health check, WebSocket and the static page."""

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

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
            message = await ws.receive_json()
            if message["type"] == "ping":
                # Send the client's own time back, so it can measure the round trip.
                await ws.send_json({"type": "pong", "t": message["t"]})
    except WebSocketDisconnect:
        pass  # The browser closed the page.


# Mounted last so routes above win over the static files.
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
