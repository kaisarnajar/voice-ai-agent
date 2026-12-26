from fastapi import WebSocket, WebSocketDisconnect

from server.audio import TTS_RATE


class Page:
    def __init__(self, ws: WebSocket):
        self.ws = ws

    async def show_state(self, state: str) -> None:
        try:
            await self.ws.send_json({"type": "state", "state": state})
        except WebSocketDisconnect:
            pass  # the browser has already left

    async def show_live_text(self, sure: str, guess: str) -> None:
        await self.ws.send_json({"type": "live_text", "sure": sure, "guess": guess})

    async def show_question(self, text: str) -> None:
        await self.ws.send_json({"type": "question", "text": text})

    async def show_sentence(self, text: str) -> None:
        await self.ws.send_json({"type": "sentence", "text": text})

    async def start_sound(self, marks: dict[str, int]) -> None:
        await self.show_state("speaking")
        await self.ws.send_json(
            {"type": "audio_start", "sample_rate": TTS_RATE, "marks": marks}
        )

    async def play(self, piece: bytes) -> None:
        await self.ws.send_bytes(piece)

    async def finish(self, marks: dict[str, int]) -> None:
        await self.ws.send_json({"type": "turn_done", "marks": marks})

    async def show_problem(self, message: str) -> None:
        try:
            await self.ws.send_json({"type": "turn_failed", "message": message})
        except WebSocketDisconnect:
            pass  # the browser has already left
