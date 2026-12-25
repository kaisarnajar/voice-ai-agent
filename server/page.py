"""Sends one turn to the user's page, piece by piece, while it happens."""

from fastapi import WebSocket, WebSocketDisconnect

from server.audio import TTS_RATE


class Page:
    def __init__(self, ws: WebSocket):
        self.ws = ws

    async def show_live_text(self, sure: str, guess: str) -> None:
        """What the user has said so far. The guess at the end may still change."""
        await self.ws.send_json({"type": "live_text", "sure": sure, "guess": guess})

    async def show_question(self, text: str) -> None:
        await self.ws.send_json({"type": "question", "text": text})

    async def show_sentence(self, text: str) -> None:
        """Add one sentence to the answer on the page."""
        await self.ws.send_json({"type": "sentence", "text": text})

    async def start_sound(self, marks: dict[str, int]) -> None:
        """Say that pieces of sound will follow, and how long each step took."""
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
            pass  # the browser left before we could tell it
