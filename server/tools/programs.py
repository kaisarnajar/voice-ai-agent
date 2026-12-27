import asyncio
import os
import signal
from collections.abc import Sequence
from pathlib import Path

MOST_LETTERS = 2000  # of the output, so the model can answer fast
SHARED_SETTINGS = ("PATH", "HOME", "USER", "LANG")


async def run_program(arguments: Sequence[str], folder: Path) -> dict:
    process = await asyncio.create_subprocess_exec(
        *arguments,
        cwd=folder,
        env=get_safe_environment(),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        start_new_session=True,  # so we can stop everything that it starts
    )
    try:
        output, _ = await process.communicate()
    finally:
        stop_group(process.pid)
    text = output.decode(errors="replace").strip()
    return {
        "worked": process.returncode == 0,
        "output": text[-MOST_LETTERS:],
        "is_complete": len(text) <= MOST_LETTERS,
    }


def get_safe_environment() -> dict[str, str]:
    """Our API keys are in the environment, and no program may see them."""
    return {name: os.environ[name] for name in SHARED_SETTINGS if name in os.environ}


def stop_group(process_id: int) -> None:
    try:
        os.killpg(process_id, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # it has already ended
