import asyncio
import os
import sys

import pytest

from server.thinking.llm import ToolCall
from server.tools.commands import create_command_tool
from server.tools.programs import MOST_LETTERS, run_program
from server.tools.registry import ToolRegistry
from server.tools.runner import ToolRunner


async def run_python(code, folder):
    return await run_program([sys.executable, "-c", code], folder)


@pytest.mark.asyncio
async def test_a_program_runs_in_the_folder(tmp_path):
    result = await run_python("import os; print(os.getcwd())", tmp_path)
    output = str(tmp_path.resolve())
    assert result == {"worked": True, "output": output, "is_complete": True}


@pytest.mark.asyncio
async def test_a_program_that_fails_says_why(tmp_path):
    result = await run_python("raise SystemExit('No tea left')", tmp_path)
    assert not result["worked"]
    assert result["output"] == "No tea left"


@pytest.mark.asyncio
async def test_only_the_end_of_a_long_output_is_kept(tmp_path):
    result = await run_python("print('a' * 5000 + 'end')", tmp_path)
    assert len(result["output"]) == MOST_LETTERS
    assert result["output"].endswith("end")
    assert not result["is_complete"]


@pytest.mark.asyncio
async def test_a_program_never_sees_our_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-key")
    result = await run_python("import os; print(dict(os.environ))", tmp_path)
    assert "secret-key" not in result["output"]
    assert "PATH" in result["output"]


@pytest.mark.asyncio
async def test_a_stopped_program_ends_with_everything_it_started(tmp_path):
    code = (
        "import subprocess, time; "
        "child = subprocess.Popen(['sleep', '60']); "
        "open('child', 'w').write(str(child.pid)); time.sleep(60)"
    )
    task = asyncio.create_task(run_python(code, tmp_path))
    async with asyncio.timeout(5):
        while not (tmp_path / "child").exists() or not (tmp_path / "child").read_text():
            await asyncio.sleep(0.01)
    child = int((tmp_path / "child").read_text())
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    async with asyncio.timeout(5):
        while is_running(child):
            await asyncio.sleep(0.01)


def is_running(process_id):
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.asyncio
@pytest.mark.parametrize("command", ["rm -rf .", "echo tea; ls", "echo", ""])
async def test_other_commands_are_refused(tmp_path, command):
    tool = create_command_tool(["echo tea"], tmp_path)
    runner = ToolRunner(ToolRegistry([tool]))
    call = ToolCall("call_1", "run_command", {"command": command})
    for has_yes in (False, True):
        result = await runner.run(call, has_yes)
        assert result.content == {
            "error": "The input command must be one of: echo tea."
        }
    assert runner.confirmation.waiting_call is None


@pytest.mark.asyncio
async def test_an_allowed_command_asks_and_then_runs(tmp_path):
    tool = create_command_tool(["echo tea; ls"], tmp_path)
    runner = ToolRunner(ToolRegistry([tool]))
    call = ToolCall("call_1", "run_command", {"command": "echo tea; ls"})
    await runner.run(call)
    assert runner.confirmation.question == "Shall I run the command echo tea; ls?"
    result = await runner.run(call, has_yes=True)
    assert result.content["output"] == "tea; ls"  # there is no shell


@pytest.mark.asyncio
async def test_a_missing_program_is_explained(tmp_path):
    tool = create_command_tool(["no-such-program"], tmp_path)
    runner = ToolRunner(ToolRegistry([tool]))
    call = ToolCall("call_1", "run_command", {"command": "no-such-program"})
    result = await runner.run(call, has_yes=True)
    assert result.is_error
