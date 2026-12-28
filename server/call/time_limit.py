import asyncio
from collections.abc import Awaitable, Callable

from server.speaking.canned import LINES

WARN_AFTER = 14 * 60.0  # seconds
GOODBYE_AFTER = 60.0  # seconds after the warning
LONGEST_EXTENSION = 30.0  # seconds after the limit, then we stop in the middle


class TimeLimit:
    """No call goes on for ever, not even one between two machines."""

    def __init__(
        self,
        speak: Callable[[], Awaitable[None]],
        end_call: Callable[[], Awaitable[None]],
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        lines: dict[str, str] = LINES,
    ):
        self.speak = speak
        self.end_call = end_call
        self.sleep = sleep
        self.lines = lines
        self.line = ""  # it waits for the next moment when nobody talks
        self.task: asyncio.Task | None = None

    def start(self) -> None:
        self.stop()
        self.task = asyncio.create_task(self.run())

    def stop(self) -> None:
        self.line = ""
        # At the end of its time it stops the call, and must not cancel itself.
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()

    async def run(self) -> None:
        await self.sleep(WARN_AFTER)
        self.line = self.lines["one_minute_left"]
        await self.speak()
        await self.sleep(GOODBYE_AFTER)
        self.line = self.lines["goodbye"]
        await self.speak()
        await self.sleep(LONGEST_EXTENSION)
        await self.end_call()

    def is_over(self) -> bool:
        return self.line == self.lines["goodbye"]

    def take_line(self) -> str:
        line = self.line
        if not self.is_over():  # after an interruption, we say that one again
            self.line = ""
        return line

    async def close(self) -> None:
        self.stop()
        if self.task:
            await asyncio.wait([self.task])
