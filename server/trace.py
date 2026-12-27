import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class TalkOverNote:
    """Somebody talked over the agent. The times are like the marks of the turn."""

    paused: int | None = None
    decided: int | None = None
    decision: str | None = None
    reason: str | None = None

    def is_false_interruption(self) -> bool:
        return self.paused is not None and self.decision == "went_on"


class Trace:
    """The time marks of one turn, in milliseconds since it started."""

    def __init__(self, turn_id: int, clock: Callable[[], float] = time.perf_counter):
        self.turn_id = turn_id
        self.clock = clock
        self.started_at = clock()
        self.marks: dict[str, int] = {}
        self.talk_overs: list[TalkOverNote] = []
        self.word_confidence: list[float | None] = []  # of the question
        self.used_draft = False
        self.dropped_drafts = 0  # since the question before this one

    def include_silence(self, silence_ms: float) -> None:
        # The user's wait begins when they stop talking.
        self.started_at -= silence_ms / 1000
        self.mark("end_noticed")

    def mark(self, name: str, seconds_from_now: float = 0.0) -> None:
        self.marks[name] = self.read_ms(seconds_from_now)

    def read_ms(self, seconds_from_now: float = 0.0) -> int:
        seconds = self.clock() - self.started_at + seconds_from_now
        return round(seconds * 1000)

    def mark_first(self, name: str) -> None:
        if name not in self.marks:
            self.mark(name)
