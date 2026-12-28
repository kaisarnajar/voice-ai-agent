import time
from collections.abc import Callable


class PlaybackClock:
    """An estimate of how many seconds of a reply the browser has played."""

    def __init__(self, clock: Callable[[], float] = time.perf_counter):
        self.clock = clock
        self.sound_seconds = 0.0  # what the browser has received
        self.played_seconds = 0.0  # until running_since
        self.running_since: float | None = None

    def start(self) -> None:
        self.sound_seconds = 0.0
        self.played_seconds = 0.0
        self.running_since = self.clock()

    def add_sound(self, seconds: float) -> None:
        self.played_seconds = self.read()
        if self.running_since is not None:
            self.running_since = self.clock()
        self.sound_seconds += seconds

    def read_seconds_left(self) -> float:
        return self.sound_seconds - self.read()

    def pause(self) -> None:
        self.played_seconds = self.read()
        self.running_since = None

    def resume(self) -> None:
        if self.running_since is None:
            self.running_since = self.clock()

    def read(self) -> float:
        if self.running_since is None:
            return self.played_seconds
        seconds = self.played_seconds + self.clock() - self.running_since
        # Without new sound, for example during a lookup, the browser waits.
        return min(seconds, self.sound_seconds)
