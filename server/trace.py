"""Records when each step of one turn happens, so we can see where time is lost.

A turn is one question from the user and one answer from the agent.
"""

import json
import time
from collections.abc import Callable
from pathlib import Path

TRACE_FILE = Path("traces.jsonl")


class Trace:
    """The time marks of one turn, in milliseconds since the turn started."""

    # perf_counter only moves forward, even if the computer's clock is changed.
    # Tests pass their own clock, so they do not have to wait.
    def __init__(self, turn_id: int, clock: Callable[[], float] = time.perf_counter):
        self.turn_id = turn_id
        self.clock = clock
        self.started_at = clock()
        self.marks: dict[str, int] = {}

    def mark(self, name: str) -> None:
        """Remember that this step happened now."""
        seconds = self.clock() - self.started_at
        self.marks[name] = round(seconds * 1000)

    def mark_first(self, name: str) -> None:
        """Like mark, but only the first time counts."""
        if name not in self.marks:
            self.mark(name)

    def duration(self, first: str, second: str) -> int:
        """How many milliseconds passed between two marks?"""
        return self.marks[second] - self.marks[first]

    def save(self, status: str, path: Path = TRACE_FILE) -> None:
        """Add this turn to the file as one line. The status says how it ended."""
        turn = {"turn_id": self.turn_id, "status": status, "marks": self.marks}
        with path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(turn) + "\n")
