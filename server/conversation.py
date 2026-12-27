from server.llm import LLMRequest
from server.prompts import VOICE_PROMPT


class ConversationMemory:
    def __init__(self):
        self.facts: list[str] = []
        self.messages: list[dict] = []
        self.earlier_messages: list[dict] = []  # before the newest turn

    def start_turn(self) -> None:
        self.earlier_messages = self.messages

    def build_request(self, question: str) -> LLMRequest:
        instructions = [VOICE_PROMPT]
        if self.facts:
            instructions.append("\n".join(self.facts))

        messages = [*self.earlier_messages, make_message("user", question)]
        return LLMRequest(instructions, messages)

    def remember(self, question: str, answer: str) -> None:
        """An interruption can call this again, with a shorter answer."""
        self.messages = [
            *self.earlier_messages,
            make_message("user", question),
            make_message("assistant", answer),
        ]


def make_message(role: str, text: str) -> dict:
    return {"role": role, "content": text}
