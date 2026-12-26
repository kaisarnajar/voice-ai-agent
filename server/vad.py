"""Hears when somebody starts and stops speaking. VAD = voice activity detection.

The Silero model runs on our own server. It knows only voice or no voice, not
who is speaking or what they say.
"""

from dataclasses import dataclass

from pysilero_vad import SileroVoiceActivityDetector

from server.audio import MIC_RATE, Rechunker, bytes_to_ms

VOICE_THRESHOLD = 0.5  # the model says 0 for no voice, and 1 for a voice
# There are short pauses between words. Only a longer one ends the speech.
SILENCE_MS = 700


@dataclass
class SpeechStarted:
    pass


@dataclass
class SpeechEnded:
    silence_ms: float  # how long it has been silent already


SpeechEvent = SpeechStarted | SpeechEnded


class SpeechDetector:
    def __init__(self):
        self.model = SileroVoiceActivityDetector()
        self.reset()

    def reset(self) -> None:
        """Forget everything, and wait for new speech."""
        self.model.reset()  # it remembers the sound before, to judge better
        self.rechunker = Rechunker(self.model.chunk_bytes())  # 32 ms
        self.is_speaking = False
        self.silence_ms = 0.0

    def add(self, sound: bytes) -> list[SpeechEvent]:
        """Add the next piece of sound. Usually, nothing has changed."""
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
