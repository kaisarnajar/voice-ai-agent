from dataclasses import dataclass

from pysilero_vad import SileroVoiceActivityDetector

from server.audio import MIC_RATE, Rechunker, bytes_to_ms

VOICE_THRESHOLD = 0.5  # 0 is no voice, 1 is a voice
SILENCE_MS = 700  # shorter pauses are only breaks between words


@dataclass
class SpeechStarted:
    pass


@dataclass
class SpeechEnded:
    silence_ms: float


SpeechEvent = SpeechStarted | SpeechEnded


class SpeechDetector:
    def __init__(self):
        self.model = SileroVoiceActivityDetector()
        self.reset()

    def reset(self) -> None:
        self.model.reset()
        self.rechunker = Rechunker(self.model.chunk_bytes())
        self.is_speaking = False
        self.silence_ms = 0.0

    def add(self, sound: bytes) -> list[SpeechEvent]:
        events = []
        for chunk in self.rechunker.add(sound):
            event = self.check(chunk)
            if event:
                events.append(event)
        return events

    def check(self, chunk: bytes) -> SpeechEvent | None:
        has_voice = self.model(chunk) >= VOICE_THRESHOLD

        if has_voice:
            self.silence_ms = 0.0
            if not self.is_speaking:
                self.is_speaking = True
                return SpeechStarted()

        elif self.is_speaking:
            self.silence_ms += bytes_to_ms(len(chunk), MIC_RATE)
            if self.silence_ms >= SILENCE_MS:
                self.is_speaking = False
                return SpeechEnded(self.silence_ms)

        return None
