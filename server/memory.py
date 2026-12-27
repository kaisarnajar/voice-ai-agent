from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import datetime

from server.llm import LLMRequest, ToolRound
from server.prompts import VOICE_PROMPT
from server.tools.registry import Tool


def read_local_time() -> datetime:
    return datetime.now().astimezone()  # with the time zone of this computer


class ConversationMemory:
    def __init__(
        self,
        tools: Sequence[Tool] = (),
        clock: Callable[[], datetime] = read_local_time,
    ):
        self.tools = list(tools)
        self.clock = clock
        self.messages: list[dict | ToolRound] = []
        self.earlier_messages: list[dict | ToolRound] = []  # before the newest turn

    def start_turn(self) -> None:
        self.earlier_messages = self.messages

    def build_request(self, question: str) -> LLMRequest:
        return self.make_request(self.earlier_messages, question)

    def build_draft_request(self, question: str) -> LLMRequest:
        """For a turn that has not started yet, and may never start."""
        return self.make_request(map(copy_results, self.messages), question)

    def make_request(
        self, earlier_messages: Iterable[dict | ToolRound], question: str
    ) -> LLMRequest:
        instructions = [VOICE_PROMPT, describe_today(self.clock())]
        messages = [*earlier_messages, make_message("user", question)]
        return LLMRequest(instructions, messages, self.tools)

    def remember(
        self, question: str, answer: str, tool_rounds: Sequence[ToolRound] = ()
    ) -> None:
        """An interruption can call this again, with a shorter answer."""
        self.messages = [
            *self.earlier_messages,
            make_message("user", question),
            *(tool_round.without_original() for tool_round in tool_rounds),
            make_message("assistant", answer),
        ]


def copy_results(message: dict | ToolRound) -> dict | ToolRound:
    if isinstance(message, ToolRound):  # a running tool may still change its results
        return replace(message, results=list(message.results))
    return message


def describe_today(now: datetime) -> str:
    return now.strftime(
        "Today is %A, %d %B %Y. The time zone of the user is %Z (UTC%:z)."
    )


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": text}
