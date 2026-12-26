import asyncio
import logging
from collections.abc import Awaitable, Callable

from server.errors import OUR_MISTAKE, ServiceError, find_first_error
from server.flux import FluxEvent, FluxSpeechToText, FluxStream, TurnChange

END_TURN = None

logger = logging.getLogger("uvicorn.error")


class Listener:
    def __init__(
        self,
        flux: FluxSpeechToText,
        on_event: Callable[[FluxEvent], Awaitable[None]],
        on_problem: Callable[[str], Awaitable[None]],
    ):
        self.flux = flux
        self.on_event = on_event
        self.on_problem = on_problem
        self.is_in_turn = False
        # Frames wait here until the connection to Flux is open.
        self.frames: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.current_task: asyncio.Task | None = None
        # A stopped task stays here until its connection is closed.
        self.tasks: set[asyncio.Task] = set()

    def start(self) -> None:
        self.stop()
        self.is_in_turn = False
        self.frames = asyncio.Queue()
        self.current_task = asyncio.create_task(self.run(self.frames))
        self.tasks.add(self.current_task)
        self.current_task.add_done_callback(self.tasks.discard)

    def add(self, frame: bytes) -> None:
        if self.current_task and not self.current_task.done():
            self.frames.put_nowait(frame)

    def forget_turn(self) -> None:
        if self.is_in_turn:
            self.frames.put_nowait(END_TURN)

    def stop(self) -> None:
        if self.current_task:
            self.current_task.cancel()
            self.current_task = None

    async def close(self) -> None:
        self.stop()
        if self.tasks:
            await asyncio.wait(self.tasks)

    async def run(self, frames: asyncio.Queue[bytes | None]) -> None:
        try:
            async with (
                self.flux.open_stream() as stream,
                asyncio.TaskGroup() as tasks,
            ):
                tasks.create_task(self.send_frames(frames, stream))
                await self.read_events(stream)
        except Exception as group:
            self.is_in_turn = False
            error = find_first_error(group)
            if isinstance(error, ServiceError):
                logger.warning("Flux stopped: %s", error)
                await self.on_problem(str(error))
            else:
                logger.exception("Flux stopped")
                await self.on_problem(OUR_MISTAKE)

    async def send_frames(
        self, frames: asyncio.Queue[bytes | None], stream: FluxStream
    ) -> None:
        while True:
            frame = await frames.get()
            if frame is END_TURN:
                await stream.end_turn()
            else:
                await stream.send_audio(frame)

    async def read_events(self, stream: FluxStream) -> None:
        async for event in stream.listen():
            if event.change is TurnChange.STARTED:
                self.is_in_turn = True
            if event.change is TurnChange.ENDED:
                self.is_in_turn = False
            await self.on_event(event)
