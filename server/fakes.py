"""Pretend AI services. They need no API keys, no internet and no money."""

import math
from array import array

from server.audio import TTS_RATE

FAKE_QUESTION = "What is the capital of France?"
FAKE_ANSWER = "The capital of France is Paris."

BEEP_PITCH = 440  # waves per second
BEEP_LOUDNESS = 8000  # the loudest possible sample is 32767


class FakeSpeechToText:
    async def transcribe(self, audio: bytes) -> str:
        return FAKE_QUESTION


class FakeLanguageModel:
    async def reply(self, messages: list[dict]) -> str:
        return FAKE_ANSWER


class FakeTextToSpeech:
    async def speak(self, text: str) -> bytes:
        return make_beep()


def make_beep() -> bytes:
    """One second of a steady tone."""
    samples = array("h")  # "h" means 16-bit whole numbers
    for position in range(TTS_RATE):
        seconds = position / TTS_RATE
        wave = math.sin(2 * math.pi * BEEP_PITCH * seconds)  # from -1 to 1
        samples.append(round(wave * BEEP_LOUDNESS))
    return samples.tobytes()
