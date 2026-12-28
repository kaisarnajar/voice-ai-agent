import asyncio

from server.call.end_reason import EndReason
from server.call.page import Page
from server.hearing.listener import Listener
from server.hearing.talk_over import TalkOver
from server.log import logger

LONGEST_WAIT_AFTER_GOODBYE = 5.0  # seconds, the user may pause it for 3
TIME_FOR_LAST_WORDS = 1.0  # seconds, a voice is noticed a moment late


class Goodbye:
    """Active while the newest reply is a goodbye. The call ends after it."""

    def __init__(self, page: Page, listener: Listener, talk_over: TalkOver):
        self.page = page
        self.listener = listener
        self.talk_over = talk_over
        self.reason: EndReason | None = None  # None: the call goes on
        self.was_played = asyncio.Event()

    @property
    def is_active(self) -> bool:
        return self.reason is not None

    def start(self, reason: EndReason) -> None:
        self.reason = reason

    def cancel(self) -> None:
        self.reason = None
        self.was_played.clear()

    async def wait_until_over(self) -> None:
        """An interruption cancels this, and then the call stays open."""
        seconds_left = self.page.read_seconds_left()
        try:
            async with asyncio.timeout(seconds_left + LONGEST_WAIT_AFTER_GOODBYE):
                await self.was_played.wait()
                await asyncio.sleep(TIME_FOR_LAST_WORDS)
                while self.listener.is_in_turn or self.talk_over.is_paused:
                    await asyncio.sleep(0.1)  # until we know the words
        except TimeoutError:
            logger.warning("The goodbye took too long")
