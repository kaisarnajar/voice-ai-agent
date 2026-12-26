import time
from collections.abc import Callable


class PlaybackClock:
    """An estimate of how many seconds of a reply the browser has played."""

    def __init__(self, clock: Callable[[], float] = time.perf_counter):
        self.clock = clock
        self.played_seconds = 0.0  # before the last pause
        self.running_since: float | None = None

    def start(self) -> None:
        self.played_seconds = 0.0
        self.running_since = self.clock()

    def pause(self) -> None:
        self.played_seconds = self.read()
        self.running_since = None

    def resume(self) -> None:
        if self.running_since is None:
            self.running_since = self.clock()

    def read(self) -> float:
        if self.running_since is None:
            return self.played_seconds
        return self.played_seconds + self.clock() - self.running_since
