import asyncio

from server.errors import ServiceError
from server.log import logger
from server.thinking.llm import LanguageModel
from server.thinking.memory import ConversationMemory

START_AT = 12  # user turns
KEPT_TURNS = 6
RETRY_AFTER = 3  # user turns
MOST_TURNS = 24  # if no summary works, we forget the older ones


class Compaction:
    """Makes a summary of the old turns in the background, so requests stay short."""

    def __init__(self, memory: ConversationMemory, language_model: LanguageModel):
        self.memory = memory
        self.language_model = language_model
        self.start_at = START_AT
        self.task: asyncio.Task[str] | None = None
        self.message_count = 0  # how many messages the summary replaces

    def check(self, is_action_running: bool) -> None:
        """Only after a turn, because a new summary makes a waiting draft useless."""
        if self.task and self.task.done():
            self.finish(self.task)
            self.task = None
        is_long = len(self.memory.find_user_turns()) >= self.start_at
        # A running action still changes its result.
        if is_long and not self.task and not is_action_running:
            self.start()

    def start(self) -> None:
        old_messages = self.memory.get_messages_before(KEPT_TURNS)
        self.message_count = len(old_messages)
        summary = self.language_model.summarize(old_messages, self.memory.summary)
        self.task = asyncio.create_task(summary)

    def finish(self, task: asyncio.Task[str]) -> None:
        error = task.exception()
        if error is None:
            self.memory.shorten(self.message_count, task.result())
            self.start_at = START_AT
            return
        # Other errors could contain words of the user.
        reason = error if isinstance(error, ServiceError) else type(error).__name__
        logger.warning("The summary failed: %s", reason)
        too_old = self.memory.get_messages_before(MOST_TURNS)
        self.memory.shorten(len(too_old), self.memory.summary)
        self.start_at = len(self.memory.find_user_turns()) + RETRY_AFTER

    async def close(self) -> None:
        if self.task:
            self.task.cancel()
            await asyncio.wait([self.task])
