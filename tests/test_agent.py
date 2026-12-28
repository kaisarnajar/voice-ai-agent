from dataclasses import replace
from pathlib import Path

import pytest
import pytest_asyncio
from test_barge_in import say_everything
from test_canned import StandInVoice
from test_idle import CLIP, SILENCE, finish_reply, get_sentences, wait_long

from server.agent import AGENT
from server.call.end_reason import EndReason
from server.call.session import Session
from server.config import load_settings
from server.services import create_services
from server.speaking.canned import CannedAudio
from server.thinking.memory import CALL_NOTE

LINES = {name: f"Tea line {name}." for name in AGENT.lines}
TEA_AGENT = replace(
    AGENT,
    prompt="You sell tea.",
    voice="tea-voice",
    tool_names=("get_weather",),
    lines=LINES,
    apology="We only have tea.",
)
KEYS = {"DEEPGRAM_API_KEY": "dg", "ANTHROPIC_API_KEY": "an"}


@pytest_asyncio.fixture
async def tea_call(browser, services, stand_in, monkeypatch):
    services.agent = TEA_AGENT
    services.canned_audio = CannedAudio(stand_in, LINES)
    for line in LINES.values():
        services.canned_audio.save(line, CLIP)
    for name in ("idle.CHECK_IN_AFTER", "idle.GOODBYE_AFTER"):
        monkeypatch.setattr(f"server.call.{name}", SILENCE)
    monkeypatch.setattr("server.call.goodbye.TIME_FOR_LAST_WORDS", SILENCE)
    session = Session(browser, services)
    session.start()
    yield session
    await session.close()


@pytest.mark.asyncio
async def test_its_own_lines_end_a_silent_call(tea_call, browser):
    for name in ("check_in", "goodbye"):
        await browser.wait_for("turn_done")
        assert get_sentences(browser) == [LINES[name]]
        assert tea_call.conversation.memory.messages == []
        await finish_reply(tea_call, browser)
        await wait_long()
    assert {"type": "call_ended", "reason": "silence"} in browser.messages


@pytest.mark.asyncio
async def test_its_other_lines_are_recognized(tea_call, browser):
    await tea_call.announce(LINES["greeting"])
    await finish_reply(tea_call, browser)
    messages = tea_call.conversation.memory.messages
    assert [m["content"] for m in messages] == [CALL_NOTE, LINES["greeting"]]

    await say_everything(tea_call, "Hold on.")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == [LINES["take_your_time"]]
    assert tea_call.conversation.memory.messages == messages


@pytest.mark.asyncio
async def test_its_time_limit_ends_with_its_goodbye(tea_call, browser):
    tea_call.time_limit.line = LINES["goodbye"]
    await tea_call.make_next_announcement()
    assert tea_call.goodbye.reason is EndReason.MAX_DURATION


@pytest.mark.asyncio
async def test_its_prompt_tools_and_apology_are_used(tea_call, browser, reply_with):
    request = tea_call.conversation.memory.build_request("Hello?")
    assert request.instructions[0] == "You sell tea."
    assert [tool.name for tool in request.tools] == ["get_weather"]

    reply_with([])
    await say_everything(tea_call, "Hello?")
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == ["We only have tea."]


@pytest.mark.asyncio
async def test_its_clips_are_made():
    await CannedAudio(StandInVoice(), LINES).make_missing_clips()
    assert len(list(Path("clips").iterdir())) == len(LINES)


@pytest.mark.parametrize(
    ("env", "voice"), [({}, "tea-voice"), ({"TTS_MODEL": "my-voice"}, "my-voice")]
)
def test_the_voice_of_the_env_file_comes_first(env, voice):
    services = create_services(load_settings(KEYS | env), TEA_AGENT)
    assert services.text_to_speech.sound_settings["model"] == voice
    assert services.canned_audio.lines == LINES
