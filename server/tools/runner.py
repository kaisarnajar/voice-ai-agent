import asyncio
import logging
from collections.abc import Sequence

from server.llm import ToolCall, ToolResult
from server.tools.registry import TemporaryToolError, Tool, ToolError, ToolRegistry

# Add a type here when a tool needs it.
PYTHON_TYPES = {"string": str}

logger = logging.getLogger("uvicorn.error")


class ToolRunner:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    async def run_all(self, tool_calls: Sequence[ToolCall]) -> list[ToolResult]:
        if all(self.only_reads(tool_call) for tool_call in tool_calls):
            return await asyncio.gather(*map(self.run, tool_calls))
        # A tool that changes something must not overtake another one.
        return [await self.run(tool_call) for tool_call in tool_calls]

    def only_reads(self, tool_call: ToolCall) -> bool:
        tool = self.registry.find(tool_call.tool_name)
        return tool is None or tool.only_reads

    async def run(self, tool_call: ToolCall) -> ToolResult:
        """Every problem becomes a result, so the call always goes on."""
        try:
            content = await self.run_tool(tool_call)
            return ToolResult(tool_call.call_id, content)
        except ToolError as error:
            problem = str(error)
        except Exception:
            logger.exception("The tool %s failed", tool_call.tool_name)
            problem = "The tool failed."
        return ToolResult(tool_call.call_id, {"error": problem}, is_error=True)

    async def run_tool(self, tool_call: ToolCall) -> dict:
        tool = self.find_tool(tool_call.tool_name)
        check_inputs(tool, tool_call.inputs)
        try:
            async with asyncio.timeout(tool.time_limit):
                return await self.try_tool(tool, tool_call.inputs)
        except TimeoutError:
            raise ToolError("The tool took too long.") from None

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
        if not isinstance(inputs[name], PYTHON_TYPES[schema["type"]]):
            raise ToolError(f"The input {name} must be a {schema['type']}.")

    for name in inputs:
        if name not in tool.inputs:
            raise ToolError(f"The tool has no input {name}.")
