from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMRequest:
    instructions: list[str]
    messages: list[dict]


class LanguageModel(Protocol):
    """What every language model must be able to do."""

    def stream_reply(self, request: LLMRequest) -> AsyncIterator[str]: ...


class AnswerCutOff(Exception):
    """The answer reached the length limit of the model."""
