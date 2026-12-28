import json

import pytest
from fastapi.testclient import TestClient
from test_barge_in import say_everything, set_heard_seconds

from server.audio import TTS_BYTES_PER_SECOND
from server.call.conversation import CALL_NOTE
from server.call.state import State
from server.main import app
from server.speaking.canned import LINES
from server.speaking.spoken_answer import INTERRUPTED, estimate_ends

GREETING = LINES["greeting"]
CLIP = b"\1\2" * (TTS_BYTES_PER_SECOND * 3)  # 6 seconds


@pytest.fixture
def no_greeting():
    """In this file the agent greets."""


@pytest.fixture
def clip(services):
    services.canned_audio.save(GREETING, CLIP)


def get_shown_text(browser):
    return " ".join(m["text"] for m in browser.messages if m["type"] == "sentence")


@pytest.mark.asyncio
async def test_the_greeting_is_played_from_its_clip(session, browser, stand_in, clip):
    await session.greet()
    await browser.wait_for("turn_done")

    assert browser.sounds == [(1).to_bytes(4, "big") + CLIP]
    assert get_shown_text(browser) == GREETING
    assert {"type": "question", "text": ""} in browser.messages
    assert "end_noticed" not in browser.messages[-1]["marks"]
    assert stand_in.requests == []

    await session.finish_playback(1)
    assert session.state is State.LISTENING
    assert session.conversation.memory.messages == [
        {"role": "user", "content": CALL_NOTE},
        {"role": "assistant", "content": GREETING},
    ]
    await session.close()


@pytest.mark.asyncio
async def test_without_a_clip_the_greeting_is_spoken_live(session, browser):
    await session.greet()
    await browser.wait_for("turn_done")
    assert b"".join(sound[4:] for sound in browser.sounds).startswith(b"Hi there!")
    assert get_shown_text(browser) == GREETING
    await session.close()


@pytest.mark.asyncio
async def test_a_second_start_does_not_greet_again(session, browser, clip):
    await session.greet()
    await browser.wait_for("turn_done")
    await session.stop(heard_seconds=1)
    await session.greet()
    assert session.reply_id == 1
    await session.close()


@pytest.mark.asyncio
async def test_a_reminder_waits_for_the_end_of_the_greeting(session, browser, clip):
    await session.greet()
    await session.announce("Time is up: tea.")
    await browser.wait_for("turn_done")
    assert "tea" not in get_shown_text(browser)
    await session.finish_playback(1)
    assert session.reply_id == 2
    await session.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("words", "heard_seconds", "remembered"),
    [
        ("Yes.", 1, None),  # only a listening sound
        ("Yes.", 5.9, GREETING),
        ("Is it raining?", 0.1, INTERRUPTED),
    ],
)
async def test_the_user_can_talk_over_the_greeting(
    session, browser, stand_in, clip, monkeypatch, words, heard_seconds, remembered
):
    monkeypatch.setattr("server.call.session.LONGEST_WAIT_FOR_BROWSER", 0.01)
    await session.greet()
    await browser.wait_for("turn_done")
    browser.messages.clear()
    set_heard_seconds(session, heard_seconds, monkeypatch)
    await say_everything(session, words)

    if remembered is None:
        assert browser.messages == []
    else:
        await browser.wait_for("turn_done")
        [[_, greeting, question]] = stand_in.requests
        assert (greeting["content"], question["content"]) == (remembered, words)
    await session.close()


def test_start_brings_the_greeting(clip):
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        while "bytes" not in (message := ws.receive()):
            assert json.loads(message["text"])["type"] != "turn_failed"
        assert message["bytes"][4:] == CLIP


def test_the_ends_of_the_sentences_are_estimated():
    assert estimate_ends(["Hi.", "How are"], 5.0) == [1.5, 5.0]
