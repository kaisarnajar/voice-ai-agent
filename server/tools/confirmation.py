from server.hearing.overlap import split_into_words
from server.hearing.yes import is_clear_yes
from server.thinking.llm import ToolCall
from server.tools.registry import Tool, ToolError

NO_WORDS = {"no", "nope", "not", "don't", "never"}


class Confirmation:
    """An action that waits until the user says yes to it."""

    def __init__(self):
        self.waiting_call: ToolCall | None = None
        self.question = ""  # what we ask the user before it
        self.is_unanswered = False  # the user said neither yes nor no

    def ask(self, tool: Tool, tool_call: ToolCall) -> dict:
        if self.waiting_call:
            raise ToolError("Not done. Only one action at a time can wait for a yes.")
        self.question = tool.make_question(**tool_call.inputs)
        self.waiting_call = tool_call
        status = "Not done yet. We ask the user first."
        return {"status": status, "question": self.question}

    def take_confirmed_call(self, user_text: str) -> ToolCall | None:
        """The very next thing that the user says decides."""
        call = self.waiting_call if self.is_yes(user_text) else None
        is_no = not NO_WORDS.isdisjoint(split_into_words(user_text.lower()))
        self.is_unanswered = bool(self.waiting_call) and not call and not is_no
        self.forget()
        return call

    def is_yes(self, user_text: str) -> bool:
        call = self.waiting_call
        return call is not None and is_clear_yes(user_text, action=call.tool_name)

    def forget(self) -> None:
        self.waiting_call = None
        self.question = ""
