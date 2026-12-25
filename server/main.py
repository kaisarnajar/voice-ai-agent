"""FastAPI app: health check and WebSocket. The page is the Next.js app in web/."""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from server.messages import HELLO, MessageError, check_frame, parse_text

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
