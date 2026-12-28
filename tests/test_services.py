import pytest

from server.config import load_settings
from server.hearing.flux import FluxSpeechToText
from server.services import create_services
from server.speaking.tts import DeepgramTextToSpeech
from server.thinking.claude import ClaudeLanguageModel


def test_all_services_are_created():
    settings = load_settings(
        {"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an", "KEY_TERMS": "Silero"}
    )
    services = create_services(settings)
    assert isinstance(services.speech_to_text, FluxSpeechToText)
    assert services.speech_to_text.end_of_turn_threshold == 0.7
    assert services.speech_to_text.eager_end_of_turn_threshold == 0.4
    assert services.speech_to_text.key_terms == ["Silero"]
    assert isinstance(services.language_model, ClaudeLanguageModel)
    assert isinstance(services.text_to_speech, DeepgramTextToSpeech)


def test_only_the_voice_uses_the_other_deepgram_server():
    env = {"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an"}
    services = create_services(load_settings({**env, "TTS_HOST": "closer.test"}))
    assert services.text_to_speech.deepgram.url == "wss://closer.test"
    assert services.speech_to_text.deepgram.url == "wss://api.deepgram.com"

    services = create_services(load_settings(env))
    assert services.text_to_speech.deepgram.url == "wss://api.deepgram.com"


def test_the_order_of_a_date_reaches_the_voice():
    env = {"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an", "DATE_ORDER": "mdy"}
    assert create_services(load_settings(env)).speech_rules.date_order == "mdy"


def test_the_workspace_exists_only_with_local_tools(tmp_path):
    env = {
        "DEEPGRAM_API_KEY": "dg",
        "ANTHROPIC_API_KEY": "an",
        "WORKSPACE_FOLDER": str(tmp_path / "agent"),
    }
    assert create_services(load_settings(env)).workspace is None
    assert not (tmp_path / "agent").exists()

    services = create_services(load_settings({**env, "LOCAL_TOOLS": "on"}))
    assert services.workspace.folder == tmp_path / "agent"


def test_the_services_need_keys():
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"):
        create_services(load_settings({}))
