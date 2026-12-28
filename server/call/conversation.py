from collections.abc import Awaitable

from server.call.idle import is_only_present
from server.call.page import Page
from server.call.turn import Turn
from server.errors import find_first_error
from server.records.trace import Trace
from server.services import Services
from server.speaking.fillers import Fillers
from server.thinking.compaction import Compaction
from server.thinking.memory import CALL_NOTE, TIMER_NOTE, ConversationMemory
from server.thinking.speculation import Drafts
from server.tools.registry import ToolRegistry
from server.tools.runner import ToolRunner

# Only for us, these are never in the memory.
CHECK_IN = "[check-in]"  # or another stored line
REPEATED = "[repeated question]"


class Conversation:
    def __init__(self, services: Services, tools: ToolRegistry):
        self.services = services
        agent = services.agent
        self.lines = agent.lines
        self.tool_runner = ToolRunner(tools)
        self.fillers = Fillers(
            agent.lookup_lines, agent.waiting_lines, agent.progress_lines
        )
        self.confirmation = self.tool_runner.confirmation
        self.drafts = Drafts(services.language_model, services.usage)
        self.memory = ConversationMemory(tools.get_all(), prompt=agent.prompt)
        self.compaction = Compaction(self.memory, services.language_model)
        self.turn: Turn | None = None  # the newest one

    async def run_turn(self, question: str, page: Page, trace: Trace) -> None:
        turn = self.start_turn(question, page, trace)
        await self.finish_turn(turn.run(self.memory.build_request(question)))

    def draft_answer(self, question: str) -> None:
        if self.get_question_to_repeat(question):
            return
        if not self.confirmation.is_yes(question):  # it runs an action first
            self.drafts.start(self.memory.build_draft_request(question))

    async def announce(self, text: str, page: Page, trace: Trace) -> None:
        """The agent speaks first, as in a greeting or when a timer ends."""
        names = ("check_in", "goodbye", "one_minute_left", "take_your_time")
        stored_lines = [self.lines[name] for name in names]
        if text in (*stored_lines, self.confirmation.question):
            await self.say_aside(text, page, trace)
            return
        # An "okay" to this must not count as a yes to an older question.
        self.confirmation.forget()
        note = CALL_NOTE if text == self.lines["greeting"] else TIMER_NOTE
        turn = self.start_turn(note, page, trace)
        await self.finish_turn(turn.announce(text))

    async def say_aside(self, text: str, page: Page, trace: Trace) -> None:
        """It is not remembered, and an action that waits for a yes goes on waiting."""
        is_repeated = text == self.confirmation.question
        turn = self.start_turn(REPEATED if is_repeated else CHECK_IN, page, trace)
        turn.is_remembered = False
        await self.finish_turn(turn.announce(text))

    def get_question_to_repeat(self, text: str) -> str:
        """A yes to the check-in is not a yes to the action that waits."""
        is_after_check_in = self.turn is not None and self.turn.question == CHECK_IN
        is_yes = is_only_present(text) or self.confirmation.is_yes(text)
        return self.confirmation.question if is_after_check_in and is_yes else ""

    def needs_yes(self) -> bool:
        """Did the newest turn ask for the user's yes to an action?"""
        is_check_in = self.turn is not None and self.turn.question == CHECK_IN
        return bool(self.confirmation.waiting_call) and not is_check_in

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
            if not turn.is_remembered:
                return
            # Remembered only now, so a failed turn leaves nothing behind.
            answer = " ".join(turn.answer.get_final_sentences())
            self.remember(turn, answer)
        except ExceptionGroup as group:
            self.confirmation.forget()  # nobody heard the question
            raise find_first_error(group) from None

    def interrupt(self, reply_id: int, heard_seconds: float) -> None:
        turn = self.turn
        if turn is None or turn.reply_id != reply_id:  # that turn has not begun yet
            return
        if not turn.is_remembered:
            turn.question = CHECK_IN  # a yes over a repeated question answers this
            return
        if not turn.answer.is_asking(heard_seconds):
            self.confirmation.forget()  # its question was not heard
        self.remember(turn, turn.answer.get_heard_text(heard_seconds))

    def remember(self, turn: Turn, answer: str) -> None:
        self.memory.remember(turn.question, answer, turn.tool_rounds)
        self.compaction.check(is_action_running=bool(self.tool_runner.actions))
