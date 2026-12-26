import pytest

from server.config import load_settings
from server.flux import FluxSpeechToText
from server.llm import ClaudeLanguageModel
from server.services import create_services
from server.stt import DeepgramSpeechToText
from server.tts import DeepgramTextToSpeech


def test_all_services_are_created():
    settings = load_settings({"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an"})
    services = create_services(settings)
    assert isinstance(services.speech_to_text, DeepgramSpeechToText)
    assert isinstance(services.language_model, ClaudeLanguageModel)
    assert isinstance(services.text_to_speech, DeepgramTextToSpeech)
    assert isinstance(services.flux, FluxSpeechToText)


def test_the_services_need_keys():
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"):
        create_services(load_settings({}))
