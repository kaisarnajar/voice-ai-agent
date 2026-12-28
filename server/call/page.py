import asyncio

from fastapi import WebSocket, WebSocketDisconnect

from server.audio import TTS_BYTES_PER_SECOND, TTS_RATE
from server.call.playback_clock import PlaybackClock
from server.log import logger

REPLY_ID_BYTES = 4  # in front of each piece of sound
LONGEST_WAIT_FOR_BROWSER = 0.5  # seconds


class Page:
    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.is_agent_speaking = False
        self.playback_clock = PlaybackClock()
        self.activity = ""  # as in "Checking the weather…"
        self.heard_seconds: asyncio.Future[float] | None = None  # while we wait for it

    async def send_if_open(self, message: dict) -> None:
        try:
            await self.ws.send_json(message)
        except WebSocketDisconnect:
            pass  # the browser has already left

    async def show_state(self, state: str) -> None:
        self.is_agent_speaking = state == "speaking"
        await self.send_if_open({"type": "state", "state": state})

    async def show_live_text(self, text: str) -> None:
        await self.send_if_open({"type": "live_text", "text": text})

    async def show_activity(self, text: str) -> None:
        if text != self.activity:
            self.activity = text
            await self.ws.send_json({"type": "activity", "text": text})

    async def show_question(self, text: str) -> None:
        await self.show_activity("")  # an interrupted turn may have left one
        await self.ws.send_json({"type": "question", "text": text})

    async def show_sentence(self, text: str) -> None:
        await self.ws.send_json({"type": "sentence", "text": text})

    async def start_sound(self, reply_id: int, marks: dict[str, int]) -> None:
        self.playback_clock.start()
        await self.show_state("speaking")
        await self.ws.send_json(
            {
                "type": "audio_start",
                "reply_id": reply_id,
                "sample_rate": TTS_RATE,
                "marks": marks,
            }
        )

    def read_seconds_left(self) -> float:
        """How long the browser still plays what it has."""
        return self.playback_clock.read_seconds_left()

    async def start_answer(self, marks: dict[str, int]) -> None:
        """After a short line. Without one, start_sound has all the times."""
        await self.ws.send_json({"type": "answer_start", "marks": marks})

    async def play(self, reply_id: int, piece: bytes) -> None:
        header = reply_id.to_bytes(REPLY_ID_BYTES, "big")
        await self.ws.send_bytes(header + piece)
        self.playback_clock.add_sound(len(piece) / TTS_BYTES_PER_SECOND)

    async def pause(self) -> None:
        self.playback_clock.pause()
        await self.send_if_open({"type": "pause"})

    async def resume(self) -> None:
        self.playback_clock.resume()
        await self.send_if_open({"type": "resume"})

    async def stop_playback(self, reply_id: int) -> float:
        """Asks the browser how many seconds of the reply the user has heard."""
        estimate = self.playback_clock.read()
        self.heard_seconds = asyncio.Future()
        await self.send_if_open({"type": "stop_playback", "reply_id": reply_id})
        try:
            return await asyncio.wait_for(self.heard_seconds, LONGEST_WAIT_FOR_BROWSER)
        except TimeoutError:
            logger.warning("The browser did not say how much was heard")
            return estimate
        finally:
            self.heard_seconds = None

    def receive_heard_seconds(self, seconds: float) -> None:
        if self.heard_seconds and not self.heard_seconds.done():
            self.heard_seconds.set_result(seconds)

    def estimate_heard_seconds(self) -> float:
        return self.playback_clock.read() if self.is_agent_speaking else 0.0

    async def finish(
        self, reply_id: int, marks: dict[str, int], needs_yes: bool = False
    ) -> None:
        await self.ws.send_json(
            {
                "type": "turn_done",
                "reply_id": reply_id,
                "marks": marks,
                "needs_yes": needs_yes,
            }
        )

    async def show_call_end(self, reason: str) -> None:
        await self.send_if_open({"type": "call_ended", "reason": reason})

    async def show_problem(self, message: str) -> None:
        await self.send_if_open({"type": "turn_failed", "message": message})
