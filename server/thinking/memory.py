import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from datetime import datetime

from server.thinking.llm import LLMRequest, ToolRound
from server.thinking.prompts import SUMMARY_NOTE, VOICE_PROMPT
from server.tools.registry import Tool

# In place of a question.
CALL_NOTE = "[the call has started]"
TIMER_NOTE = "[a timer has ended]"


def read_local_time() -> datetime:
    return datetime.now().astimezone()  # with the time zone of this computer


class ConversationMemory:
    def __init__(
        self,
        tools: Sequence[Tool] = (),
        clock: Callable[[], datetime] = read_local_time,
        prompt: str = VOICE_PROMPT,
    ):
        self.tools = list(tools)
        self.clock = clock
        self.prompt = prompt
        self.summary = ""  # of everything before the messages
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
        instructions = [self.prompt, describe_today(self.clock())]
        messages = [*earlier_messages, make_message("user", question)]
        if self.summary:  # quoted, so that it cannot look like the end of our note
            note = SUMMARY_NOTE % json.dumps(self.summary, ensure_ascii=False)
            messages.insert(0, make_message("user", note))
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

    def find_user_turns(self) -> list[int]:
        return [
            position
            for position, message in enumerate(self.messages)
            if is_from_user(message)
        ]

    def get_messages_before(self, kept_turns: int) -> list[dict | ToolRound]:
        """Everything before the newest user turns."""
        starts = self.find_user_turns()
        return self.messages[: starts[-kept_turns]] if len(starts) > kept_turns else []

    def shorten(self, message_count: int, summary: str) -> None:
        self.summary = summary
        self.messages = self.messages[message_count:]
        self.earlier_messages = self.earlier_messages[message_count:]


def is_from_user(message: dict | ToolRound) -> bool:
    if isinstance(message, ToolRound) or message["role"] != "user":
        return False
    return message["content"] not in (CALL_NOTE, TIMER_NOTE)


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
