import asyncio
from collections.abc import Awaitable, Callable

from server.errors import OUR_MISTAKE, ServiceError, find_first_error
from server.hearing.flux import FluxEvent, FluxSpeechToText, FluxStream, TurnChange
from server.log import logger

END_TURN = None


class Listener:
    def __init__(
        self,
        flux: FluxSpeechToText,
        on_event: Callable[[FluxEvent], Awaitable[None]],
        on_break: Callable[[], Awaitable[None]],
        on_problem: Callable[[str], Awaitable[None]],
    ):
        self.flux = flux
        self.on_event = on_event
        self.on_break = on_break
        self.on_problem = on_problem
        self.has_worked = False
        self.is_in_turn = False
        # Frames wait here until the connection to Flux is open.
        self.frames: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.current_task: asyncio.Task | None = None
        # A stopped task stays here until its connection is closed.
        self.tasks: set[asyncio.Task] = set()

    def start(self) -> None:
        self.stop()
        self.frames = asyncio.Queue()
        self.current_task = asyncio.create_task(self.run(self.frames))
        self.tasks.add(self.current_task)
        self.current_task.add_done_callback(self.tasks.discard)

    def add(self, frame: bytes) -> None:
        if self.is_running():
            self.frames.put_nowait(frame)

    def is_running(self) -> bool:
        return self.current_task is not None and not self.current_task.done()

    def forget_turn(self) -> None:
        if self.is_in_turn:
            self.frames.put_nowait(END_TURN)

    def stop(self) -> None:
        if self.current_task:
            self.current_task.cancel()
            self.current_task = None
        self.is_in_turn = False

    async def close(self) -> None:
        self.stop()
        if self.tasks:
            await asyncio.wait(self.tasks)

    async def run(self, frames: asyncio.Queue[bytes | None]) -> None:
        try:
            await self.keep_listening(frames)
        except Exception:  # our own mistake, so the user gets no details
            logger.exception("Flux stopped")
            await self.on_break()
            await self.on_problem(OUR_MISTAKE)

    async def keep_listening(self, frames: asyncio.Queue[bytes | None]) -> None:
        while True:
            self.has_worked = False
            error = await self.listen_until_break(frames)
            self.is_in_turn = False  # the new connection does not know this turn
            await self.on_break()
            if not self.has_worked:
                logger.warning("Flux stopped: %s", error)
                await self.on_problem(str(error))
                return
            logger.warning("Flux stopped, so we connect again: %s", error)

    async def listen_until_break(
        self, frames: asyncio.Queue[bytes | None]
    ) -> ServiceError:
        try:
            async with (
                self.flux.open_stream() as stream,
                asyncio.TaskGroup() as tasks,
            ):
                tasks.create_task(self.send_frames(frames, stream))
                await self.read_events(stream)
        except Exception as group:
            error = find_first_error(group)
            if isinstance(error, ServiceError):
                return error
            raise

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
            self.has_worked = True
            if event.change is TurnChange.STARTED:
                self.is_in_turn = True
            if event.change is TurnChange.ENDED:
                self.is_in_turn = False
            await self.on_event(event)
