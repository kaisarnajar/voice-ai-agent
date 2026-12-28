from collections.abc import Awaitable

from server.canned import LINES
from server.errors import find_first_error
from server.fillers import Fillers
from server.memory import ConversationMemory
from server.page import Page
from server.services import Services
from server.speculation import Drafts
from server.tools.registry import ToolRegistry
from server.tools.runner import ToolRunner
from server.trace import Trace
from server.turn import Turn

# In the memory, in place of a question.
CALL_NOTE = "[the call has started]"
TIMER_NOTE = "[a timer has ended]"


class Conversation:
    def __init__(self, services: Services, tools: ToolRegistry):
        self.services = services
        self.tool_runner = ToolRunner(tools)
        self.fillers = Fillers()
        self.drafts = Drafts(services.language_model)
        self.memory = ConversationMemory(tools.get_all())
        self.turn: Turn | None = None  # the newest one

    async def run_turn(self, question: str, page: Page, trace: Trace) -> None:
        turn = self.start_turn(question, page, trace)
        await self.finish_turn(turn.run(self.memory.build_request(question)))

    def draft_answer(self, question: str) -> None:
        if not self.tool_runner.is_confirmation(question):  # it runs an action first
            self.drafts.start(self.memory.build_draft_request(question))

    async def announce(self, text: str, page: Page, trace: Trace) -> None:
        """The agent speaks first, as in a greeting or when a timer ends."""
        # An "okay" to this must not count as a yes to an older question.
        self.tool_runner.forget_waiting_call()
        note = CALL_NOTE if text == LINES["greeting"] else TIMER_NOTE
        turn = self.start_turn(note, page, trace)
        await self.finish_turn(turn.announce(text))

    def start_turn(self, question: str, page: Page, trace: Trace) -> Turn:
        self.turn = Turn(
            trace.turn_id,
            question,
            self.services,
            self.drafts,
            self.tool_runner,
            self.fillers,
            page,
            trace,
        )
        self.memory.start_turn()
        return self.turn

    async def finish_turn(self, work: Awaitable[None]) -> None:
        turn = self.turn
        try:
            await work
            # Remembered only now, so a failed turn leaves nothing behind.
            answer = " ".join(turn.answer.get_final_sentences())
            self.memory.remember(turn.question, answer, turn.tool_rounds)
        except ExceptionGroup as group:
            self.tool_runner.forget_waiting_call()  # nobody heard the question
            raise find_first_error(group) from None

    def interrupt(self, reply_id: int, heard_seconds: float) -> None:
        turn = self.turn
        if turn is None or turn.reply_id != reply_id:  # that turn has not begun yet
            return
        if turn.has_failed:  # it leaves nothing behind
            return
        if not turn.answer.is_asking(heard_seconds):
            self.tool_runner.forget_waiting_call()  # its question was not heard
        answer = turn.answer.get_heard_text(heard_seconds)
        self.memory.remember(turn.question, answer, turn.tool_rounds)
