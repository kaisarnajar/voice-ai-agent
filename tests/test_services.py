import pytest

from server.claude import ClaudeLanguageModel
from server.config import load_settings
from server.flux import FluxSpeechToText
from server.services import create_services
from server.tts import DeepgramTextToSpeech


def test_all_services_are_created():
    settings = load_settings(
        {"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an", "KEY_TERMS": "Silero"}
    )
    services = create_services(settings)
    assert isinstance(services.speech_to_text, FluxSpeechToText)
    assert services.speech_to_text.key_terms == ["Silero"]
    assert isinstance(services.language_model, ClaudeLanguageModel)
    assert isinstance(services.text_to_speech, DeepgramTextToSpeech)


def test_the_services_need_keys():
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"):
        create_services(load_settings({}))
