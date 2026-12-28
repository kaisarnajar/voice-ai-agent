import asyncio
from collections.abc import Awaitable, Callable

from server.hearing.overlap import YES_WORDS, split_into_words

CHECK_IN_AFTER = 8.0  # seconds
GOODBYE_AFTER = 8.0  # seconds after the check-in
HOLD_FOR = 30.0  # seconds before the check-in, after "hold on"
PRESENT_WORDS = YES_WORDS | {"am", "here", "i", "i'm", "still"}


class IdleClock:
    """Runs only while we wait for the user: first a check-in, then a goodbye."""

    def __init__(self, speak: Callable[[str], Awaitable[None]], lines: dict[str, str]):
        self.speak = speak
        self.lines = lines
        self.has_checked_in = False  # since the user spoke
        self.is_on_hold = False  # the user has asked us to wait
        self.task: asyncio.Task | None = None

    def start(self) -> None:
        self.stop()
        self.task = asyncio.create_task(self.wait())

    def stop(self) -> None:
        # Our own line also ends the waiting, and must not cancel itself.
        if self.task and self.task is not asyncio.current_task():
            self.task.cancel()

    def hear_user(self) -> None:
        self.has_checked_in = False

    def reset(self) -> None:
        self.has_checked_in = False
        self.is_on_hold = False

    def hold(self) -> None:
        self.has_checked_in = False
        self.is_on_hold = True

    async def wait(self) -> None:
        if self.has_checked_in:
            await asyncio.sleep(GOODBYE_AFTER)
            await self.speak(self.lines["goodbye"])
        else:
            await asyncio.sleep(HOLD_FOR if self.is_on_hold else CHECK_IN_AFTER)
            self.is_on_hold = False
            self.has_checked_in = True
            await self.speak(self.lines["check_in"])

    async def close(self) -> None:
        self.stop()
        if self.task:
            await asyncio.wait([self.task])


def is_only_present(text: str) -> bool:
    """As in "Yes, I'm still here.", which asks for nothing."""
    words = split_into_words(text.lower().replace("’", "'"))
    return bool(words) and all(word in PRESENT_WORDS for word in words)
