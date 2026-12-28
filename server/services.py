from dataclasses import dataclass, field

import httpx2

from server.canned import CannedAudio
from server.claude import ClaudeLanguageModel, create_client
from server.claude_web import ClaudeWeb
from server.config import Settings
from server.deepgram import DeepgramClient
from server.flux import FluxSpeechToText
from server.llm import LanguageModel
from server.speech_text import DEFAULT_RULES, SpeechRules
from server.tools.weather import WeatherService
from server.tools.web import Web
from server.tools.workspace import Workspace
from server.tts import DeepgramTextToSpeech


@dataclass
class Services:
    speech_to_text: FluxSpeechToText
    language_model: LanguageModel
    text_to_speech: DeepgramTextToSpeech
    canned_audio: CannedAudio
    weather: WeatherService
    web: Web
    workspace: Workspace | None = None  # None: no tools for this computer
    commands: list[str] = field(default_factory=list)
    speech_rules: SpeechRules = DEFAULT_RULES


def create_services(settings: Settings) -> Services:
    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key)
    claude = create_client(settings.anthropic_api_key)
    workspace = None
    if settings.has_local_tools:
        workspace = Workspace(settings.workspace_folder)
    voice_deepgram = DeepgramClient(settings.deepgram_api_key, settings.tts_host)
    text_to_speech = DeepgramTextToSpeech(settings.tts_model, voice_deepgram)
    return Services(
        speech_to_text=FluxSpeechToText(
            settings.flux_model,
            settings.end_of_turn_threshold,
            settings.eager_end_of_turn_threshold,
            deepgram,
            settings.key_terms,
        ),
        language_model=ClaudeLanguageModel(settings.llm_model, claude),
        text_to_speech=text_to_speech,
        canned_audio=CannedAudio(text_to_speech),
        weather=WeatherService(httpx2.AsyncClient()),
        web=ClaudeWeb(settings.llm_model, claude),
        workspace=workspace,
        commands=settings.allowed_commands,
        speech_rules=SpeechRules(settings.date_order),
    )
