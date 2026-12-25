"""The three AI services that one turn needs, and how we choose them.

The real services and the fakes have the same functions. So the rest of the
app does not need to know which ones it is using.
"""

from dataclasses import dataclass
from typing import Protocol

from server.config import Settings
from server.fakes import FakeLanguageModel, FakeSpeechToText, FakeTextToSpeech


class SpeechToText(Protocol):
    async def transcribe(self, audio: bytes) -> str:
        """Turn the user's speech (16 kHz) into text."""


class LanguageModel(Protocol):
    async def reply(self, messages: list[dict]) -> str:
        """Write the agent's answer to the conversation so far."""


class TextToSpeech(Protocol):
    async def speak(self, text: str) -> bytes:
        """Turn the answer into sound (24 kHz)."""


@dataclass
class Services:
    speech_to_text: SpeechToText
    language_model: LanguageModel
    text_to_speech: TextToSpeech


def create_services(settings: Settings) -> Services:
    if settings.use_fake_services:
        return Services(FakeSpeechToText(), FakeLanguageModel(), FakeTextToSpeech())

    raise RuntimeError(
        "The real services are not ready yet. "
        "Add USE_FAKE_SERVICES=true to your .env file."
    )
