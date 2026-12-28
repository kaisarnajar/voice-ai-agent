import asyncio
from collections.abc import Coroutine
from typing import Any


class RunningTasks(set[asyncio.Task]):
    """Each task stays here until it has really ended, so that none is lost."""

    def start(self, work: Coroutine[Any, Any, None]) -> asyncio.Task:
        task = asyncio.create_task(work)
        self.add(task)
        task.add_done_callback(self.discard)
        return task

    async def wait(self) -> None:
        if self:
            await asyncio.wait(self)


def stop_task(task: asyncio.Task | None) -> None:
    """Not the task that runs this line, and not one that is stopping already."""
    if task and task is not asyncio.current_task() and not task.cancelling():
        task.cancel()
