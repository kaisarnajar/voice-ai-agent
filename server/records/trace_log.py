import asyncio
import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from server.log import logger
from server.records.trace import Trace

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

    def take_trace(self, turn_id: int) -> Trace | None:
        """After this, only the caller can save the line of this turn."""
        trace = self.open_trace
        if trace is None or trace.turn_id != turn_id:
            return None
        self.open_trace = None
        return trace

    def end_turn(
        self, turn_id: int, status: str, heard_seconds: float | None = None
    ) -> None:
        trace = self.take_trace(turn_id)
        if trace:
            self.save(trace, status, heard_seconds)

    def save(self, trace: Trace, status: str, heard_seconds: float | None) -> None:
        if heard_seconds is not None:
            is_possible = math.isfinite(heard_seconds)  # it may come from the browser
            heard_seconds = round(heard_seconds, 2) if is_possible else None
        false_interruptions = [
            note for note in trace.talk_overs if note.is_false_interruption()
        ]
        line = json.dumps(
            {
                "call": self.call_id,
                "turn": trace.turn_id,
                "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "status": status,
                "marks": trace.marks,
                "word_confidence": trace.word_confidence,
                "heard_seconds": heard_seconds,
                "talk_overs": [asdict(note) for note in trace.talk_overs],
                "false_interruptions": len(false_interruptions),
                "used_draft": trace.used_draft,
                "dropped_drafts": trace.dropped_drafts,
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
