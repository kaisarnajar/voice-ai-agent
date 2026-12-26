from dataclasses import dataclass

from server.config import Settings
from server.deepgram import DeepgramClient
from server.flux import FluxSpeechToText
from server.llm import ClaudeLanguageModel, create_client
from server.stt import DeepgramSpeechToText
from server.tts import DeepgramTextToSpeech


@dataclass
class Services:
    speech_to_text: DeepgramSpeechToText
    language_model: ClaudeLanguageModel
    text_to_speech: DeepgramTextToSpeech
    flux: FluxSpeechToText


def create_services(settings: Settings) -> Services:
    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key)
    claude = create_client(settings.anthropic_api_key)
    return Services(
        DeepgramSpeechToText(settings.stt_model, deepgram),
        ClaudeLanguageModel(settings.llm_model, claude),
        DeepgramTextToSpeech(settings.tts_model, deepgram),
        FluxSpeechToText(settings.flux_model, settings.end_of_turn_threshold, deepgram),
    )
