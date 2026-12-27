from dataclasses import dataclass

from server.claude import ClaudeLanguageModel, create_client
from server.config import Settings
from server.deepgram import DeepgramClient
from server.flux import FluxSpeechToText
from server.llm import LanguageModel
from server.tts import DeepgramTextToSpeech


@dataclass
class Services:
    speech_to_text: FluxSpeechToText
    language_model: LanguageModel
    text_to_speech: DeepgramTextToSpeech


def create_services(settings: Settings) -> Services:
    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key)
    return Services(
        FluxSpeechToText(
            settings.flux_model,
            settings.end_of_turn_threshold,
            deepgram,
            settings.key_terms,
        ),
        create_language_model(settings),
        DeepgramTextToSpeech(settings.tts_model, deepgram),
    )


def create_language_model(settings: Settings) -> LanguageModel:
    client = create_client(settings.anthropic_api_key)
    return ClaudeLanguageModel(settings.llm_model, client)
