import asyncio
from collections.abc import Awaitable, Callable

from server.overlap import YES_WORDS, split_into_words

CHECK_IN_AFTER = 8.0  # seconds
PRESENT_WORDS = YES_WORDS | {"am", "here", "i", "i'm", "still"}


class IdleClock:
    """Runs only while we wait for the user, and checks in once."""

    def __init__(self, check_in: Callable[[], Awaitable[None]]):
        self.check_in = check_in
        self.has_checked_in = False  # since the user spoke
        self.task: asyncio.Task | None = None

    def start(self) -> None:
        self.stop()
        if not self.has_checked_in:
            self.task = asyncio.create_task(self.wait())

    def stop(self) -> None:
        # The check-in itself also ends the waiting, and must not cancel itself.
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()

    def hear_user(self) -> None:
        self.has_checked_in = False

    async def wait(self) -> None:
        await asyncio.sleep(CHECK_IN_AFTER)
        self.has_checked_in = True
        await self.check_in()

    async def close(self) -> None:
        self.stop()
        if self.task:
            await asyncio.wait([self.task])


def is_only_present(text: str) -> bool:
    """As in "Yes, I'm still here.", which asks for nothing."""
    words = split_into_words(text.lower().replace("’", "'"))
    return bool(words) and all(word in PRESENT_WORDS for word in words)
