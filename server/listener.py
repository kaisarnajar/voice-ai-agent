import asyncio
import logging
import time

from server.flux import FluxSpeechToText, FluxStream, TurnChange

logger = logging.getLogger("uvicorn.error")


class Listener:
    def __init__(self, flux: FluxSpeechToText):
        self.flux = flux
        self.started_at = 0.0
        # Frames wait here until the connection to Flux is open.
        self.frames: asyncio.Queue[bytes] = asyncio.Queue()
        self.current_task: asyncio.Task | None = None
        # A stopped task stays here until its connection is closed.
        self.tasks: set[asyncio.Task] = set()

    def start(self) -> None:
        self.stop()
        self.started_at = time.perf_counter()
        self.frames = asyncio.Queue()
        self.current_task = asyncio.create_task(self.run(self.frames))
        self.tasks.add(self.current_task)
        self.current_task.add_done_callback(self.tasks.discard)

    def add(self, frame: bytes) -> None:
        if self.current_task and not self.current_task.done():
            self.frames.put_nowait(frame)

    def stop(self) -> None:
        if self.current_task:
            self.current_task.cancel()
            self.current_task = None

    async def close(self) -> None:
        self.stop()
        if self.tasks:
            await asyncio.wait(self.tasks)

    async def run(self, frames: asyncio.Queue[bytes]) -> None:
        try:
            async with (
                self.flux.open_stream() as stream,
                asyncio.TaskGroup() as tasks,
            ):
                tasks.create_task(self.send_frames(frames, stream))
                await self.read_events(stream)
        except Exception:  # nothing depends on Flux yet, so the session goes on
            logger.exception("Flux stopped")

    async def send_frames(
        self, frames: asyncio.Queue[bytes], stream: FluxStream
    ) -> None:
        while True:
            await stream.send_audio(await frames.get())

    async def read_events(self, stream: FluxStream) -> None:
        async for event in stream.listen():
            if event.change is not TurnChange.UPDATED:
                self.log(f"Flux: {event.change.name}: {event.text}")

    def log(self, text: str) -> None:
        seconds = time.perf_counter() - self.started_at
        logger.info("[%.2f s] %s", seconds, text)
