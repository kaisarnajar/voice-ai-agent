import asyncio
from collections.abc import Sequence

from server.hearing.overlap import split_into_words
from server.hearing.yes import is_clear_yes
from server.log import logger
from server.thinking.llm import ToolCall, ToolResult
from server.tools.corrections import STOP_ASKING, Corrections
from server.tools.registry import (
    TemporaryToolError,
    Tool,
    ToolError,
    ToolRegistry,
    WrongInputError,
)

# Add a type here when a tool needs it.
PYTHON_TYPES = {"string": str, "integer": int}
NO_WORDS = {"no", "nope", "not", "don't", "never"}
STILL_RUNNING = {"status": "It has started and is still running."}


class ToolRunner:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.corrections = Corrections()
        self.waiting_call: ToolCall | None = None  # until the user says yes
        self.actions: set[asyncio.Task] = set()  # they are running now
        self.question = ""  # what we ask the user before the waiting call
        self.is_unanswered = False  # the user said neither yes nor no to it
        self.is_only_call = True  # of the round that runs now
        self.has_ended_call = False  # with the newest question of the user

    def take_confirmed_call(self, user_text: str) -> ToolCall | None:
        """The very next thing that the user says decides."""
        call = self.waiting_call if self.is_confirmation(user_text) else None
        is_no = not NO_WORDS.isdisjoint(split_into_words(user_text.lower()))
        self.is_unanswered = bool(self.waiting_call) and not call and not is_no
        self.has_ended_call = False
        self.forget_waiting_call()
        return call

    def is_confirmation(self, user_text: str) -> bool:
        call = self.waiting_call
        return call is not None and is_clear_yes(user_text, action=call.tool_name)

    def forget_waiting_call(self) -> None:
        self.waiting_call = None
        self.question = ""

    async def run_all(self, tool_calls: Sequence[ToolCall]) -> list[ToolResult]:
        """Together, so it is only for calls that change nothing."""
        return await asyncio.gather(*map(self.run, tool_calls))

    async def run_in_order(
        self, tool_calls: Sequence[ToolCall], results: list[ToolResult], has_yes: bool
    ) -> None:
        """Fills in the results one by one, because the user may interrupt."""
        for position, tool_call in enumerate(tool_calls):
            if self.is_action(tool_call, has_yes):
                await self.run_action(tool_call, results, position, has_yes)
            else:
                results[position] = await self.run(tool_call, has_yes)

    async def run_action(
        self,
        tool_call: ToolCall,
        results: list[ToolResult],
        position: int,
        has_yes: bool,
    ) -> None:
        async def run_to_the_end() -> None:
            results[position] = await self.run(tool_call, has_yes)

        results[position] = ToolResult(tool_call.call_id, STILL_RUNNING)
        action = asyncio.create_task(run_to_the_end())
        self.actions.add(action)
        action.add_done_callback(self.actions.discard)
        await asyncio.shield(action)  # an interruption stops only our waiting

    async def close(self) -> None:
        for action in self.actions:
            action.cancel()
        await asyncio.gather(*self.actions, return_exceptions=True)

    def is_action(self, tool_call: ToolCall, has_yes: bool) -> bool:
        """Will this call change something now, and not only ask?"""
        tool = self.registry.find(tool_call.tool_name)
        if tool is None or not tool.changes_something:
            return False
        return has_yes or tool.make_question is None

    def only_read(self, tool_calls: Sequence[ToolCall]) -> bool:
        tools = [self.registry.find(tool_call.tool_name) for tool_call in tool_calls]
        return not any(tool and tool.changes_something for tool in tools)

    def describe_activity(self, tool_calls: Sequence[ToolCall], has_yes: bool) -> str:
        """What the page shows, but not for a tool that only asks for a yes now."""
        for tool_call in tool_calls:
            tool = self.registry.find(tool_call.tool_name)
            if tool and tool.activity and (has_yes or not tool.make_question):
                return tool.activity
        return ""

    def has_slow_tool(self, tool_calls: Sequence[ToolCall]) -> bool:
        tools = [self.registry.find(tool_call.tool_name) for tool_call in tool_calls]
        return any(tool is not None and tool.is_slow for tool in tools)

    async def run(self, tool_call: ToolCall, has_yes: bool = False) -> ToolResult:
        """Every problem becomes a result, so the call always goes on."""
        try:
            content = await self.run_tool(tool_call, has_yes)
            self.corrections.add_success(self.find_tool(tool_call.tool_name).topic)
            return ToolResult(tool_call.call_id, content)
        except WrongInputError as error:
            problem = self.explain_wrong_input(tool_call, error)
        except ToolError as error:
            problem = str(error)
        except Exception:
            logger.exception("The tool %s failed", tool_call.tool_name)
            problem = "The tool failed."
        return ToolResult(tool_call.call_id, {"error": problem}, is_error=True)

    def explain_wrong_input(self, tool_call: ToolCall, error: WrongInputError) -> str:
        topic = self.find_tool(tool_call.tool_name).topic
        self.corrections.add_failure(topic)
        if self.corrections.must_stop(topic):
            return f"{error} {STOP_ASKING}"
        return str(error)

    async def run_tool(self, tool_call: ToolCall, has_yes: bool) -> dict:
        tool = self.find_tool(tool_call.tool_name)
        check_inputs(tool, tool_call.inputs)
        if tool.make_question and not has_yes:
            return self.ask_first(tool, tool_call)
        if tool.ends_call:
            self.check_end()
            self.has_ended_call = True
        try:
            async with asyncio.timeout(tool.time_limit):
                return await self.try_tool(tool, tool_call.inputs)
        except TimeoutError:
            raise ToolError("The tool took too long.") from None

    def check_end(self) -> None:
        if not self.is_only_call:
            raise ToolError("Not ended. First tell the user what the other tools did.")
        if self.is_unanswered:
            self.is_unanswered = False  # we refuse only once
            raise ToolError(
                "Not ended. The last action is not done, because the user did not say"
                " yes. Tell them, and ask if they still want it."
            )

    def ask_first(self, tool: Tool, tool_call: ToolCall) -> dict:
        if self.waiting_call:
            raise ToolError("Not done. Only one action at a time can wait for a yes.")
        self.question = tool.make_question(**tool_call.inputs)
        self.waiting_call = tool_call
        status = "Not done yet. We ask the user first."
        return {"status": status, "question": self.question}

    async def try_tool(self, tool: Tool, inputs: dict) -> dict:
        try:
            return await tool.run(**inputs)
        except TemporaryToolError:
            if not tool.only_reads:  # a second try could do it twice
                raise
            return await tool.run(**inputs)

    def find_tool(self, name: str) -> Tool:
        tool = self.registry.find(name)
        if tool is None:
            names = ", ".join(tool.name for tool in self.registry.get_all())
            raise ToolError(f"There is no tool {name}. You can use: {names}.")
        return tool


def check_inputs(tool: Tool, inputs: dict | None) -> None:
    if not isinstance(inputs, dict):
        raise ToolError("The inputs are not a valid JSON object.")

    for name, schema in tool.inputs.items():
        if name not in inputs:
            raise ToolError(f"The input {name} is missing.")
        if type(inputs[name]) is not PYTHON_TYPES[schema["type"]]:
            raise ToolError(f"The input {name} must be a {schema['type']}.")
        if "enum" in schema and inputs[name] not in schema["enum"]:
            choices = ", ".join(schema["enum"])
            raise ToolError(f"The input {name} must be one of: {choices}.")

    for name in inputs:
        if name not in tool.inputs:
            raise ToolError(f"The tool has no input {name}.")
