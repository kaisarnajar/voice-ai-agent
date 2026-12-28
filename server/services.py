from dataclasses import dataclass, field, replace

import httpx2

from server.agent import AGENT, Agent
from server.call.limits import Limits
from server.config import Settings
from server.deepgram import DeepgramClient
from server.hearing.flux import FluxSpeechToText
from server.records.usage import Usage
from server.speaking.canned import CannedAudio
from server.speaking.speech_text import DEFAULT_RULES, SpeechRules
from server.speaking.tts import DeepgramTextToSpeech
from server.thinking.claude import ClaudeLanguageModel, create_client
from server.thinking.claude_web import ClaudeWeb
from server.thinking.llm import LanguageModel
from server.tools.weather import WeatherService
from server.tools.web import Web
from server.tools.workspace import Workspace


@dataclass
class Services:
    speech_to_text: FluxSpeechToText
    language_model: LanguageModel
    text_to_speech: DeepgramTextToSpeech
    canned_audio: CannedAudio
    weather: WeatherService
    web: Web
    agent: Agent = AGENT
    workspace: Workspace | None = None  # None: no tools for this computer
    commands: list[str] = field(default_factory=list)
    speech_rules: SpeechRules = DEFAULT_RULES
    usage: Usage = field(default_factory=Usage)
    limits: Limits = field(default_factory=Limits)  # the same for all calls

    def for_one_call(self) -> "Services":
        """All calls share the connections, but each one counts its own usage."""
        usage = Usage()
        return replace(
            self,
            language_model=self.language_model.count_in(usage),
            web=self.web.count_in(usage),
            usage=usage,
        )


def create_services(settings: Settings, agent: Agent = AGENT) -> Services:
    settings.require_keys()
    deepgram = DeepgramClient(settings.deepgram_api_key)
    claude = create_client(settings.anthropic_api_key)
    workspace = None
    if settings.has_local_tools:
        workspace = Workspace(settings.workspace_folder)
    voice_deepgram = DeepgramClient(settings.deepgram_api_key, settings.tts_host)
    text_to_speech = DeepgramTextToSpeech(
        settings.tts_model or agent.voice, voice_deepgram
    )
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
        canned_audio=CannedAudio(text_to_speech, agent.lines),
        weather=WeatherService(httpx2.AsyncClient()),
        web=ClaudeWeb(settings.llm_model, claude),
        agent=agent,
        workspace=workspace,
        commands=settings.allowed_commands,
        speech_rules=SpeechRules(settings.date_order),
        limits=Limits(settings.max_calls, settings.max_dollars_per_day),
    )
