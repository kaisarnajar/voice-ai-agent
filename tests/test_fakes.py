"""Tests for the fake services and for choosing them."""

import pytest

from server.audio import TTS_RATE, bytes_to_ms
from server.config import load_settings
from server.fakes import FAKE_ANSWER, FAKE_QUESTION
from server.services import create_services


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


def test_the_fakes_are_off_unless_we_ask_for_them():
    settings = load_settings({})
    with pytest.raises(RuntimeError, match="USE_FAKE_SERVICES=true"):
        create_services(settings)
