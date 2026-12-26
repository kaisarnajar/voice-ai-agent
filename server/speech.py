import asyncio
import time
from collections.abc import AsyncIterator

from server.audio import FRAME_MS

MAX_FRAMES = 60_000 // FRAME_MS  # one minute
NO_MORE_FRAMES = None


class LiveSpeech:
    def __init__(self):
        # Frames wait here until the connection to Deepgram is open.
        self.frames: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.frame_count = 0
        self.finished = asyncio.Event()
        self.finished_at = 0.0
        self.silence_ms = 0.0

    def add(self, frame: bytes) -> None:
        if self.frame_count == MAX_FRAMES:
            return
        self.frames.put_nowait(frame)
        self.frame_count += 1
        if self.frame_count == MAX_FRAMES:
            self.frames.put_nowait(NO_MORE_FRAMES)

    def finish(self, silence_ms: float = 0.0) -> None:
        self.silence_ms = silence_ms
        # The user stopped talking before the silence, not after it.
        self.finished_at = time.perf_counter() - silence_ms / 1000
        self.finished.set()
        self.frames.put_nowait(NO_MORE_FRAMES)

    async def read(self) -> AsyncIterator[bytes]:
        while (frame := await self.frames.get()) is not NO_MORE_FRAMES:
            yield frame
