from collections.abc import Sequence

from server.llm import LLMRequest, ToolRound
from server.prompts import VOICE_PROMPT
from server.tools.registry import Tool


class ConversationMemory:
    def __init__(self, tools: Sequence[Tool] = ()):
        self.tools = list(tools)
        self.facts: list[str] = []
        self.messages: list[dict | ToolRound] = []
        self.earlier_messages: list[dict | ToolRound] = []  # before the newest turn

    def start_turn(self) -> None:
        self.earlier_messages = self.messages

    def build_request(self, question: str) -> LLMRequest:
        instructions = [VOICE_PROMPT]
        if self.facts:
            instructions.append("\n".join(self.facts))

        messages = [*self.earlier_messages, make_message("user", question)]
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


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": text}
