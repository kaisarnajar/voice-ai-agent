import asyncio
from collections.abc import Sequence

from server.llm import ToolCall, ToolResult
from server.log import logger
from server.tools.registry import TemporaryToolError, Tool, ToolError, ToolRegistry
from server.yes import is_clear_yes

# Add a type here when a tool needs it.
PYTHON_TYPES = {"string": str, "integer": int}


class ToolRunner:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.waiting_call: ToolCall | None = None  # until the user says yes
        self.question = ""  # what we ask the user before the waiting call

    def take_confirmed_call(self, user_text: str) -> ToolCall | None:
        """The very next thing that the user says decides."""
        call = self.waiting_call
        self.forget_waiting_call()
        if call and is_clear_yes(user_text, action=call.tool_name):
            return call
        return None

    def forget_waiting_call(self) -> None:
        self.waiting_call = None
        self.question = ""

    async def run_all(self, tool_calls: Sequence[ToolCall]) -> list[ToolResult]:
        if all(self.only_reads(tool_call) for tool_call in tool_calls):
            return await asyncio.gather(*map(self.run, tool_calls))
        # A tool that changes something must not overtake another one.
        return [await self.run(tool_call) for tool_call in tool_calls]

    def only_reads(self, tool_call: ToolCall) -> bool:
        tool = self.registry.find(tool_call.tool_name)
        return tool is None or tool.only_reads

    def has_slow_tool(self, tool_calls: Sequence[ToolCall]) -> bool:
        tools = [self.registry.find(tool_call.tool_name) for tool_call in tool_calls]
        return any(tool is not None and tool.is_slow for tool in tools)

    async def run(self, tool_call: ToolCall, has_yes: bool = False) -> ToolResult:
        """Every problem becomes a result, so the call always goes on."""
        try:
            content = await self.run_tool(tool_call, has_yes)
            return ToolResult(tool_call.call_id, content)
        except ToolError as error:
            problem = str(error)
        except Exception:
            logger.exception("The tool %s failed", tool_call.tool_name)
            problem = "The tool failed."
        return ToolResult(tool_call.call_id, {"error": problem}, is_error=True)

    async def run_tool(self, tool_call: ToolCall, has_yes: bool) -> dict:
        tool = self.find_tool(tool_call.tool_name)
        check_inputs(tool, tool_call.inputs)
        if tool.make_question and not has_yes:
            return self.ask_first(tool, tool_call)
        try:
            async with asyncio.timeout(tool.time_limit):
                return await self.try_tool(tool, tool_call.inputs)
        except TimeoutError:
            raise ToolError("The tool took too long.") from None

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
