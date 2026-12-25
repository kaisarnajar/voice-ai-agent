"""Tests for the fake services and for choosing them."""

import pytest

from server.audio import TTS_RATE, bytes_to_ms
from server.config import load_settings
from server.fakes import FAKE_ANSWER, FAKE_QUESTION
from server.llm import ClaudeLanguageModel
from server.services import create_services
from server.stt import DeepgramSpeechToText
from server.tts import DeepgramTextToSpeech


@pytest.mark.asyncio
async def test_the_fakes_can_do_a_whole_turn_without_keys():
    settings = load_settings({"USE_FAKE_SERVICES": "true"})
    settings.require_keys()  # must not complain
    services = create_services(settings)

    question = await services.speech_to_text.transcribe(bytes(640))
    assert question == FAKE_QUESTION

    messages = [{"role": "user", "content": question}]
    answer = await services.language_model.reply(messages)
    assert answer == FAKE_ANSWER

    sound = await services.text_to_speech.speak(answer)
    assert bytes_to_ms(len(sound), TTS_RATE) == 1000
    assert any(sound)  # not only silence


def test_the_real_services_are_used_when_we_have_keys():
    settings = load_settings({"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an"})
    services = create_services(settings)
    assert isinstance(services.speech_to_text, DeepgramSpeechToText)
    assert isinstance(services.language_model, ClaudeLanguageModel)
    assert isinstance(services.text_to_speech, DeepgramTextToSpeech)


def test_the_real_services_need_keys():
    with pytest.raises(RuntimeError, match="Add DEEPGRAM_API_KEY"):
        create_services(load_settings({}))
