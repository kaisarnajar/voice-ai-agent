from fastapi import WebSocket, WebSocketDisconnect

from server.audio import TTS_RATE


class Page:
    def __init__(self, ws: WebSocket):
        self.ws = ws

    async def send_if_open(self, message: dict) -> None:
        try:
            await self.ws.send_json(message)
        except WebSocketDisconnect:
            pass  # the browser has already left

    async def show_state(self, state: str) -> None:
        await self.send_if_open({"type": "state", "state": state})

    async def show_live_text(self, text: str) -> None:
        await self.send_if_open({"type": "live_text", "text": text})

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
        await self.send_if_open({"type": "turn_failed", "message": message})
