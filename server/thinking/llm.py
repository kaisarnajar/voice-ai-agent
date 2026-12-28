from collections.abc import AsyncGenerator
from dataclasses import dataclass, field, replace
from typing import Any, Protocol

from server.records.usage import Usage
from server.tools.registry import Tool


@dataclass
class ToolCall:
    call_id: str
    tool_name: str
    inputs: dict | None  # None: we could not read them


@dataclass
class ToolRequest:
    """The model asks us to run tools before it goes on."""

    text: str  # what the model said before it asked
    tool_calls: list[ToolCall]
    original: Any = None  # the model wants it back unchanged during this turn


@dataclass
class ToolResult:
    call_id: str
    content: dict
    is_error: bool = False


@dataclass
class ToolRound:
    """A request and its results stay together, because no model accepts only one."""

    request: ToolRequest
    results: list[ToolResult]

    def without_original(self) -> "ToolRound":
        return ToolRound(replace(self.request, original=None), self.results)


@dataclass
class LLMRequest:
    instructions: list[str]
    messages: list[dict | ToolRound]
    tools: list[Tool] = field(default_factory=list)
    can_use_tools: bool = True  # False: the model must answer in words


class LanguageModel(Protocol):
    """What every language model must be able to do."""

    def stream_reply(
        self, request: LLMRequest
    ) -> AsyncGenerator[str | ToolRequest]: ...

    async def summarize(
        self, messages: list[dict | ToolRound], older_summary: str = ""
    ) -> str: ...

    async def warm_up(self) -> None: ...

    def count_in(self, usage: Usage) -> "LanguageModel":
        """The same model, but it adds its tokens to this usage."""
        ...


class AnswerCutOff(Exception):
    """The answer reached the length limit of the model."""
