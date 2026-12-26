import time
from collections.abc import Callable

from pysilero_vad import SileroVoiceActivityDetector

from server.audio import Rechunker

VOICE_THRESHOLD = 0.5  # 0 is no voice, 1 is a voice
LONGEST_SILENCE_MS = 6000  # Flux ends a turn after 5 seconds of silence


class SilenceStopwatch:
    def __init__(self, clock: Callable[[], float] = time.perf_counter):
        self.clock = clock
        self.model = SileroVoiceActivityDetector()
        self.reset()

    def reset(self) -> None:
        self.model.reset()
        self.rechunker = Rechunker(self.model.chunk_bytes())
        self.last_voice_at: float | None = None

    def add(self, sound: bytes) -> None:
        for chunk in self.rechunker.add(sound):
            if self.model(chunk) >= VOICE_THRESHOLD:
                self.last_voice_at = self.clock()

    def read_ms(self) -> float | None:
        if self.last_voice_at is None:
            return None
        silence_ms = (self.clock() - self.last_voice_at) * 1000
        if silence_ms > LONGEST_SILENCE_MS:
            return None  # that voice was not part of this question
        return silence_ms
