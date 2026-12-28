import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_barge_in import say, say_everything, set_heard_seconds
from test_end_call import ENDING, ending, short_wait  # noqa: F401
from test_idle import (  # noqa: F401
    CHECK_IN,
    GOODBYE,
    call,
    conversation,
    finish_reply,
    goodbye,
)
from test_max_duration import clock  # noqa: F401
from test_turn_ws import talk

from server.hearing.flux import TurnChange
from server.main import app
from server.speaking.spoken_answer import INTERRUPTED
from server.thinking.llm import ToolCall, ToolRequest

TIME = ToolCall("call_1", "get_time", {})


async def read_calls(session):
    """After the page was closed."""
    await session.close()
    return [json.loads(path.read_text()) for path in sorted(Path("calls").iterdir())]


def get_transcript(saved_call):
    return [(line["who"], line["text"]) for line in saved_call["transcript"]]


@pytest.mark.asyncio
async def test_a_goodbye_gives_one_file_with_all_words(ending, browser):  # noqa: F811
    await say_everything(ending, "Bye bye.")
    await finish_reply(ending, browser)
    message = await browser.wait_for("call_ended")
    assert message["reason"] == "user_said_goodbye"

    [saved_call] = await read_calls(ending)
    assert saved_call["end_reason"] == "user_said_goodbye"
    assert saved_call["call"] == ending.trace_log.call_id
    assert saved_call["seconds"] >= 0
    lines = sorted(get_transcript(saved_call))
    assert lines == [
        ("agent", "Goodbye, take care!"),
        ("user", "Bye bye."),
        ("user", "That's all, bye."),
    ]


@pytest.mark.asyncio
async def test_a_closed_page_keeps_only_the_heard_words(call, browser, reply_with):  # noqa: F811
    reply_with([ToolRequest("", [TIME])], ["It is noon. The sun is high."])
    await say_everything(call, "What time is it?")
    await browser.wait_for("turn_done")
    call.page.playback_clock.read = lambda: 1.0
    [saved_call] = await read_calls(call)
    assert saved_call["end_reason"] == "user_hung_up"
    question, answer = saved_call["transcript"]
    assert question["text"] == "What time is it?"
    assert answer["text"] == f"It is noon. {INTERRUPTED}"
    assert answer["tools"] == ["get_time"]


@pytest.mark.asyncio
async def test_a_sentence_without_a_known_end_leaves_a_note(call, browser):  # noqa: F811
    await say_everything(call, "Hello.")
    await browser.wait_for("turn_done")
    call.conversation.turn.answer.sentence_ends = []  # it is still being made
    [saved_call] = await read_calls(call)
    assert get_transcript(saved_call)[1] == ("agent", INTERRUPTED)


@pytest.mark.asyncio
async def test_silence_and_the_stored_lines_are_saved(goodbye, browser):  # noqa: F811
    await finish_reply(goodbye, browser)
    await browser.wait_for("call_ended")
    [saved_call] = await read_calls(goodbye)
    assert saved_call["end_reason"] == "silence"
    assert get_transcript(saved_call) == [("agent", CHECK_IN), ("agent", GOODBYE)]


@pytest.mark.asyncio
@pytest.mark.parametrize("is_goodbye_heard", [True, False])
async def test_the_time_limit_is_a_reason(clock, session, browser, is_goodbye_heard):  # noqa: F811
    await clock.move_on()
    await finish_reply(session, browser)
    if not is_goodbye_heard:
        await say(session, "And then", TurnChange.STARTED)
        await clock.move_on()
    await clock.move_on()
    if is_goodbye_heard:
        await finish_reply(session, browser)
    await browser.wait_for("call_ended")
    [saved_call] = await read_calls(session)
    assert saved_call["end_reason"] == "max_duration"


@pytest.mark.asyncio
async def test_a_cancelled_goodbye_is_no_reason(ending, browser, monkeypatch):  # noqa: F811
    set_heard_seconds(ending, 0.5, monkeypatch)
    await say_everything(ending, "Wait, what about Italy?")
    [saved_call] = await read_calls(ending)
    assert saved_call["end_reason"] == "user_hung_up"
    _, goodbye_line, question = get_transcript(saved_call)
    assert goodbye_line == ("agent", f"Goodbye, take… {INTERRUPTED}")
    assert question == ("user", "Wait, what about Italy?")


@pytest.mark.asyncio
async def test_each_start_has_its_own_file(call, browser):  # noqa: F811
    await say_everything(call, "Hello.")
    await finish_reply(call, browser)
    await call.stop(heard_seconds=0)
    await call.stop(heard_seconds=0)
    call.start()
    first, second = await read_calls(call)
    assert first["end_reason"] == "user_pressed_stop"
    assert len(first["transcript"]) == 2
    assert second["end_reason"] == "user_hung_up"
    assert second["transcript"] == []


@pytest.mark.asyncio
async def test_without_a_start_there_is_no_file(session):
    await session.stop(heard_seconds=0)
    await session.close()
    assert not Path("calls").exists()


@pytest.mark.asyncio
async def test_a_full_disk_is_only_a_warning(call, caplog):  # noqa: F811
    Path("calls").write_text("This is not a folder.")
    await say_everything(call, "My secret.")
    await call.close()
    assert "Cannot save the call" in caplog.text
    assert "secret" not in caplog.text


def test_a_closed_connection_is_saved():
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        talk(ws)
        while ws.receive_json()["type"] != "question":
            pass
    [path] = Path("calls").iterdir()
    assert json.loads(path.read_text())["end_reason"] == "user_hung_up"
