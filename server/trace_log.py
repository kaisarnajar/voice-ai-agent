import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from server.log import logger
from server.trace import Trace

TRACE_FILE = Path("traces.jsonl")


class TraceLog:
    """Saves one line for each turn of a call."""

    def __init__(self, path: Path = TRACE_FILE):
        self.path = path
        self.call_id = uuid4().hex[:8]
        self.open_trace: Trace | None = None  # its turn is not over yet
        # One thread keeps the lines in order, and the sound does not wait for it.
        self.writer = ThreadPoolExecutor(max_workers=1)

    def start_turn(self, trace: Trace) -> None:
        self.open_trace = trace

    def end_turn(self, turn_id: int, status: str) -> None:
        trace = self.open_trace
        if trace is None or trace.turn_id != turn_id:
            return  # this turn has its line already
        self.open_trace = None
        line = json.dumps(
            {
                "call": self.call_id,
                "turn": turn_id,
                "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "status": status,
                "marks": trace.marks,
            }
        )
        self.writer.submit(self.write, line)

    def mark_browser_audio(self, turn_id: int, seconds_from_now: float) -> None:
        trace = self.open_trace
        if trace and trace.turn_id == turn_id:
            trace.mark("browser_audio", seconds_from_now)

    def write(self, line: str) -> None:
        try:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
        except OSError as error:
            logger.warning("Cannot save a trace: %s", error)

    async def close(self) -> None:
        await asyncio.to_thread(self.writer.shutdown)
