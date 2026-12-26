import time
from collections.abc import Callable
from enum import Enum, auto

from pysilero_vad import SileroVoiceActivityDetector

from server.audio import BYTES_PER_SAMPLE, MIC_RATE, Rechunker

VOICE_THRESHOLD = 0.5  # 0 is no voice, 1 is a voice
LONGEST_SILENCE_MS = 6000  # Flux ends a turn after 5 seconds of silence

SPEECH_STARTS_AFTER_MS = 300  # a click or a short noise is not speech
SPEECH_ENDS_AFTER_MS = 500


class VoiceDetector:
    def __init__(self):
        self.model = SileroVoiceActivityDetector()
        chunk_samples = self.model.chunk_bytes() // BYTES_PER_SAMPLE
        self.chunk_ms = chunk_samples * 1000 / MIC_RATE
        self.reset()

    def reset(self) -> None:
        self.model.reset()
        self.rechunker = Rechunker(self.model.chunk_bytes())

    def find_voice(self, sound: bytes) -> list[bool]:
        chunks = self.rechunker.add(sound)
        return [self.model(chunk) >= VOICE_THRESHOLD for chunk in chunks]


class SilenceStopwatch:
    def __init__(self, clock: Callable[[], float] = time.perf_counter):
        self.clock = clock
        self.detector = VoiceDetector()
        self.reset()

    def reset(self) -> None:
        self.detector.reset()
        self.last_voice_at: float | None = None

    def add(self, sound: bytes) -> None:
        for has_voice in self.detector.find_voice(sound):
            if has_voice:
                self.last_voice_at = self.clock()

    def read_ms(self) -> float | None:
        if self.last_voice_at is None:
            return None
        silence_ms = (self.clock() - self.last_voice_at) * 1000
        if silence_ms > LONGEST_SILENCE_MS:
            return None  # that voice was not part of this question
        return silence_ms


class SpeechChange(Enum):
    STARTED = auto()
    ENDED = auto()


class SpeechWatcher:
    def __init__(self):
        self.detector = VoiceDetector()
        self.reset()

    def reset(self) -> None:
        self.detector.reset()
        self.is_speech = False
        self.voice_ms = 0.0
        self.silence_ms = 0.0

    def add(self, sound: bytes) -> SpeechChange | None:
        change = None
        for has_voice in self.detector.find_voice(sound):
            change = self.follow(has_voice) or change
        return change

    def follow(self, has_voice: bool) -> SpeechChange | None:
        if has_voice:
            self.voice_ms += self.detector.chunk_ms
            self.silence_ms = 0.0
        else:
            self.silence_ms += self.detector.chunk_ms

        if not self.is_speech and self.voice_ms >= SPEECH_STARTS_AFTER_MS:
            self.is_speech = True
            return SpeechChange.STARTED

        if self.silence_ms >= SPEECH_ENDS_AFTER_MS:
            self.voice_ms = 0.0
            if self.is_speech:
                self.is_speech = False
                return SpeechChange.ENDED
        return None
