from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Protocol

from server.tools.registry import Tool


@dataclass
class LLMRequest:
    instructions: list[str]
    messages: list[dict]
    tools: list[Tool] = field(default_factory=list)


class LanguageModel(Protocol):
    """What every language model must be able to do."""

    def stream_reply(self, request: LLMRequest) -> AsyncIterator[str]: ...


class AnswerCutOff(Exception):
    """The answer reached the length limit of the model."""
