import time
from collections.abc import Callable


class Trace:
    """The time marks of one turn, in milliseconds since it started."""

    def __init__(self, turn_id: int, clock: Callable[[], float] = time.perf_counter):
        self.turn_id = turn_id
        self.clock = clock
        self.started_at = clock()
        self.marks: dict[str, int] = {}

    def include_silence(self, silence_ms: float) -> None:
        # The user's wait begins when they stop talking.
        self.started_at -= silence_ms / 1000
        self.mark("end_noticed")

    def mark(self, name: str, seconds_from_now: float = 0.0) -> None:
        seconds = self.clock() - self.started_at + seconds_from_now
        self.marks[name] = round(seconds * 1000)

    def mark_first(self, name: str) -> None:
        if name not in self.marks:
            self.mark(name)
