import asyncio
import logging

import pytest
from fastapi.testclient import TestClient
from test_barge_in import get_types, say, say_everything
from test_calls import get_transcript, read_calls
from test_confirm import QUESTION, SAVE_TEA, saved  # noqa: F401
from test_drafts import WAIT, draft, model  # noqa: F401
from test_idle import (  # noqa: F401
    CHECK_IN,
    SILENCE,
    call,
    conversation,
    finish_reply,
    get_sentences,
    goodbye,
    has_ended,
    wait_long,
)
from traces import read_traces

from server.call.state import State
from server.hearing.flux import TurnChange
from server.main import app
from server.speaking.spoken_answer import INTERRUPTED
from server.thinking.llm import ToolRequest

EMAIL = "tea.lover@mail.example"


async def type_text(session, text, heard_seconds=0.0):
    await session.answer_typed_text(text, heard_seconds)


@pytest.mark.asyncio
async def test_a_typed_question_gets_a_spoken_answer(call, browser, stand_in, caplog):  # noqa: F811
    caplog.set_level(logging.DEBUG)
    await type_text(call, f"  {EMAIL} ")
    await finish_reply(call, browser)
    assert browser.sounds
    assert stand_in.requests == [[{"role": "user", "content": EMAIL}]]

    [saved_call] = await read_calls(call)
    assert ("user", EMAIL) in get_transcript(saved_call)
    [trace] = read_traces()
    assert trace["status"] == "done"
    assert "end_noticed" not in trace["marks"]
    assert EMAIL not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["Why?", "Okay.", "Answer to: Hello."])
async def test_typing_over_the_answer_always_interrupts(call, browser, stand_in, text):  # noqa: F811
    await say_everything(call, "Hello.")
    await browser.wait_for("turn_done")
    await call.talk_over.pause_agent()
    browser.messages.clear()

    await type_text(call, text, heard_seconds=0.4)
    await browser.wait_for("turn_done")
    assert "stop_playback" not in get_types(browser)  # the page did it already
    assert stand_in.requests[1] == [
        {"role": "user", "content": "Hello."},
        {"role": "assistant", "content": f"Answer… {INTERRUPTED}"},
        {"role": "user", "content": text},
    ]


@pytest.mark.asyncio
async def test_typing_while_the_agent_thinks_replaces_the_question(
    call,  # noqa: F811
    browser,
    model,  # noqa: F811
):
    model.answers = [[WAIT], ["Mars is red."]]
    await say_everything(call, "Hello.")
    await asyncio.sleep(0.01)
    await type_text(call, "What about Mars?", heard_seconds=9)
    await browser.wait_for("turn_done")
    assert get_sentences(browser) == ["Mars is red."]


@pytest.mark.asyncio
async def test_a_typed_text_replaces_a_sentence_that_is_not_finished(
    call,  # noqa: F811
    browser,
    model,  # noqa: F811
):
    model.answers = [[WAIT], ["Mars is red."]]
    call.listener.is_in_turn = True
    await draft(call, "My address")
    await type_text(call, EMAIL)
    await say(call, "My address is", TurnChange.ENDED)
    await browser.wait_for("turn_done")
    assert [request["content"] for request in model.requests] == ["My address", EMAIL]
    assert model.open_streams == 0


@pytest.mark.asyncio
async def test_a_text_during_a_spoken_interruption_waits_for_it(
    call,  # noqa: F811
    browser,
    stand_in,
):
    await say_everything(call, "Hello.")
    await browser.wait_for("turn_done")
    speech = asyncio.create_task(say(call, "What about", TurnChange.STARTED))
    await browser.wait_for("stop_playback")
    await type_text(call, EMAIL, heard_seconds=0.4)
    await speech
    await asyncio.sleep(0.01)
    assert stand_in.requests[1][1]["content"] == f"Answer… {INTERRUPTED}"
    assert stand_in.requests[1][-1]["content"] == EMAIL
    assert browser.messages[-1]["type"] == "turn_done"


@pytest.mark.asyncio
async def test_a_typed_yes_confirms_even_over_the_question(
    call,  # noqa: F811
    browser,
    reply_with,
    saved,  # noqa: F811
):
    reply_with([ToolRequest("", [SAVE_TEA])], ["Done."])
    await type_text(call, "Save tea.")
    await browser.wait_for("turn_done")
    browser.messages.clear()
    await type_text(call, "yes", heard_seconds=0.1)
    await browser.wait_for("turn_done")
    assert saved == ["tea"]


@pytest.mark.asyncio
async def test_a_typed_text_over_the_goodbye_keeps_the_call_open(goodbye, browser):  # noqa: F811
    await type_text(goodbye, "Wait, one question.", heard_seconds=0.2)
    await browser.wait_for("turn_done")
    await wait_long()
    assert not has_ended(browser)
    assert goodbye.listener.is_running()


@pytest.mark.asyncio
async def test_hold_on_and_stop_work_as_when_spoken(call, browser, stand_in):  # noqa: F811
    await type_text(call, "hold on")
    await finish_reply(call, browser)
    assert call.idle_clock.is_on_hold
    await type_text(call, "stop")
    assert call.state is State.LISTENING
    assert stand_in.requests == []


@pytest.mark.asyncio
async def test_no_check_in_while_the_user_is_typing(call, browser, monkeypatch):  # noqa: F811
    monkeypatch.setattr("server.call.idle.HOLD_FOR", SILENCE * 2)
    for _ in range(6):
        call.wait_for_typing()
        await asyncio.sleep(SILENCE)
    assert get_sentences(browser) == []
    await wait_long()
    assert get_sentences(browser) == [CHECK_IN]


def test_a_typed_text_starts_no_call(stand_in):
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "typing"})
        ws.send_json({"type": "typed_text", "text": "Hello?", "heard_seconds": 0})
        ws.send_json({"type": "ping", "t": 1})
        assert ws.receive_json()["type"] == "pong"
    assert stand_in.requests == []
