"""The user's speech for one question. It is used while the user still talks."""

import asyncio
import time
from collections.abc import AsyncIterator

from server.audio import FRAME_MS

MAX_FRAMES = 60_000 // FRAME_MS  # one minute
NO_MORE_FRAMES = None  # the last thing in the queue


class LiveSpeech:
    def __init__(self):
        # Frames wait here until the connection to Deepgram is open.
        self.frames: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.frame_count = 0
        self.finished = asyncio.Event()  # the user has stopped talking
        self.finished_at = 0.0

    def add(self, frame: bytes) -> None:
        """Add the next frame. After one minute, we stop listening."""
        if self.frame_count == MAX_FRAMES:
            return
        self.frames.put_nowait(frame)
        self.frame_count += 1
        if self.frame_count == MAX_FRAMES:
            self.frames.put_nowait(NO_MORE_FRAMES)

    def finish(self) -> None:
        self.finished_at = time.perf_counter()
        self.finished.set()
        self.frames.put_nowait(NO_MORE_FRAMES)

    async def read(self) -> AsyncIterator[bytes]:
        """Hand over each frame as soon as it is there."""
        while (frame := await self.frames.get()) is not NO_MORE_FRAMES:
            yield frame
