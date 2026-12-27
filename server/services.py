from dataclasses import dataclass, field

import httpx2

from server.claude import ClaudeLanguageModel, create_client
from server.config import Settings
from server.deepgram import DeepgramClient
from server.flux import FluxSpeechToText
from server.llm import LanguageModel
from server.tools.weather import WeatherService
from server.tools.workspace import Workspace
from server.tts import DeepgramTextToSpeech


@dataclass
class Services:
    speech_to_text: FluxSpeechToText
    language_model: LanguageModel
    text_to_speech: DeepgramTextToSpeech
    weather: WeatherService
    workspace: Workspace | None = None  # None: no tools for this computer
    commands: list[str] = field(default_factory=list)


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
        WeatherService(httpx2.AsyncClient()),
        Workspace(settings.workspace_folder) if settings.has_local_tools else None,
        settings.allowed_commands,
    )


def create_language_model(settings: Settings) -> LanguageModel:
    client = create_client(settings.anthropic_api_key)
    return ClaudeLanguageModel(settings.llm_model, client)
