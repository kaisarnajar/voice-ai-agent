"""The three AI services that one turn needs."""

from dataclasses import dataclass

from server.config import Settings
from server.deepgram import DeepgramClient, create_http_client
from server.llm import ClaudeLanguageModel, create_client
from server.stt import DeepgramSpeechToText
from server.tts import DeepgramTextToSpeech


@dataclass
class Services:
    speech_to_text: DeepgramSpeechToText
    language_model: ClaudeLanguageModel
    text_to_speech: DeepgramTextToSpeech


def create_services(settings: Settings) -> Services:
    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key, create_http_client())
    claude = create_client(settings.anthropic_api_key)
    return Services(
        DeepgramSpeechToText(settings.stt_model, deepgram),
        ClaudeLanguageModel(settings.llm_model, claude),
        DeepgramTextToSpeech(settings.tts_model, deepgram),
    )
