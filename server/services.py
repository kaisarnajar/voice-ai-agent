"""The three AI services that one turn needs, and how we choose them.

The real services and the fakes have the same functions. So the rest of the
app does not need to know which ones it is using.
"""

from dataclasses import dataclass
from typing import Protocol

import httpx

from server.config import Settings
from server.deepgram import DeepgramClient
from server.fakes import FakeLanguageModel, FakeSpeechToText, FakeTextToSpeech
from server.llm import ClaudeLanguageModel, create_client
from server.stt import DeepgramSpeechToText
from server.tts import DeepgramTextToSpeech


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

    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key, httpx.AsyncClient())
    claude = create_client(settings.anthropic_api_key)
    return Services(
        DeepgramSpeechToText(settings.stt_model, deepgram),
        ClaudeLanguageModel(settings.llm_model, claude),
        DeepgramTextToSpeech(settings.tts_model, deepgram),
    )
