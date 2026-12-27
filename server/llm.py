from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Protocol

from server.tools.registry import Tool


@dataclass
class LLMRequest:
    instructions: list[str]
    messages: list[dict]
    tools: list[Tool] = field(default_factory=list)


@dataclass
class ToolCall:
    """The model asks us to run a tool."""

    call_id: str
    tool_name: str
    inputs: dict | None  # None: we could not read them


@dataclass
class ToolResult:
    call_id: str
    content: dict
    is_error: bool = False


class LanguageModel(Protocol):
    """What every language model must be able to do."""

    def stream_reply(self, request: LLMRequest) -> AsyncIterator[str | ToolCall]: ...


class AnswerCutOff(Exception):
    """The answer reached the length limit of the model."""
