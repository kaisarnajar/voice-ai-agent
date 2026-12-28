import shlex
from collections.abc import Sequence
from pathlib import Path

from server.tools.programs import run_program
from server.tools.registry import Tool, ToolError


def create_command_tool(commands: Sequence[str], folder: Path) -> Tool:
    async def run(command: str) -> dict:
        try:
            return await run_program(shlex.split(command), folder)
        except OSError:
            raise ToolError(f"The command {command} cannot start.") from None

    return Tool(
        name="run_command",
        description=(
            "Run one of the allowed commands in the workspace folder. "
            "No other command is possible, and no other options."
        ),
        inputs={
            "command": {
                "type": "string",
                "enum": list(commands),
                "description": "Exactly one of the allowed commands",
            }
        },
        run=run,
        activity="Running the command…",
        time_limit=30.0,
        only_reads=False,
        make_question=lambda command: f"Shall I run the command {command}?",
    )
