from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass


class ToolError(Exception):
    """A tool could not do its job. The text is for the language model."""


class WrongInputError(ToolError):
    """The user can correct it."""


class TemporaryToolError(ToolError):
    """A second try may work."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str  # tells the language model when to use the tool
    inputs: dict[str, dict]  # name -> JSON Schema, and all of them are required
    run: Callable[..., Awaitable[dict]]
    time_limit: float = 5.0  # seconds
    only_reads: bool = True
    is_slow: bool = False  # then the agent says a short line first
    ends_call: bool = False  # then the model is not asked again
    # With a question, the tool runs only after the user has said yes to it.
    make_question: Callable[..., str] | None = None
    activity: str = ""  # what the page shows while the tool works

    @property
    def topic(self) -> str:
        """Both tools for orders need the same number, so they share a topic."""
        return ", ".join(self.inputs)

    @property
    def changes_something(self) -> bool:
        return not self.only_reads or self.make_question is not None

    def make_input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": self.inputs,
            "required": list(self.inputs),
            "additionalProperties": False,
        }


class ToolRegistry:
    def __init__(self, tools: Iterable[Tool]):
        self.tools: dict[str, Tool] = {}
        for tool in tools:
            if tool.name in self.tools:
                raise ValueError(f"Two tools have the name {tool.name}.")
            self.tools[tool.name] = tool

    def find(self, name: str) -> Tool | None:
        return self.tools.get(name)

    def get_all(self) -> list[Tool]:
        return list(self.tools.values())
