import asyncio
from collections.abc import Awaitable
from pathlib import Path

from server.errors import find_first_error
from server.fillers import Fillers
from server.memory import ConversationMemory
from server.page import Page
from server.services import Services
from server.tools.registry import ToolRegistry
from server.tools.runner import ToolRunner
from server.trace import TRACE_FILE, Trace
from server.turn import Turn

TIMER_NOTE = "[a timer has ended]"  # in the memory, in place of a question


class Conversation:
    def __init__(
        self,
        services: Services,
        tools: ToolRegistry,
        trace_file: Path = TRACE_FILE,
    ):
        self.services = services
        self.tool_runner = ToolRunner(tools)
        self.fillers = Fillers()
        self.trace_file = trace_file
        self.memory = ConversationMemory(tools.get_all())
        self.turn: Turn | None = None  # the newest one

    async def run_turn(
        self, reply_id: int, question: str, silence_ms: float | None, page: Page
    ) -> Trace:
        trace = Trace(turn_id=reply_id)
        if silence_ms is not None:
            trace.include_silence(silence_ms)
        turn = self.start_turn(reply_id, question, page, trace)
        return await self.finish_turn(turn.run(self.memory.build_request(question)))

    async def announce(self, reply_id: int, text: str, page: Page) -> Trace:
        """The agent speaks first, for example when a timer ends."""
        # An "okay" to this must not count as a yes to an older question.
        self.tool_runner.forget_waiting_call()
        turn = self.start_turn(reply_id, TIMER_NOTE, page, Trace(turn_id=reply_id))
        return await self.finish_turn(turn.announce(text))

    def start_turn(
        self, reply_id: int, question: str, page: Page, trace: Trace
    ) -> Turn:
        self.turn = Turn(
            reply_id,
            question,
            self.services,
            self.tool_runner,
            self.fillers,
            page,
            trace,
        )
        self.memory.start_turn()
        return self.turn

    async def finish_turn(self, work: Awaitable[None]) -> Trace:
        turn = self.turn
        status = "error"
        try:
            await work
            # Remembered only now, so a failed turn leaves nothing behind.
            answer = " ".join(turn.answer.get_final_sentences())
            self.memory.remember(turn.question, answer, turn.tool_rounds)
            status = "done"
            return turn.trace
        except asyncio.CancelledError:
            status = "stopped"  # the user interrupted, or left
            raise
        except ExceptionGroup as group:
            self.tool_runner.forget_waiting_call()  # nobody heard the question
            raise find_first_error(group) from None
        finally:
            turn.trace.save(status, self.trace_file)

    def interrupt(self, reply_id: int, heard_seconds: float) -> None:
        turn = self.turn
        if turn is None or turn.reply_id != reply_id:  # that turn has not begun yet
            return
        if not turn.answer.is_asking(heard_seconds):
            self.tool_runner.forget_waiting_call()  # its question was not heard
        answer = turn.answer.get_heard_text(heard_seconds)
        self.memory.remember(turn.question, answer, turn.tool_rounds)
