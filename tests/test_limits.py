import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_end_call import ending, short_wait  # noqa: F401
from test_idle import call, conversation, finish_reply  # noqa: F401

from server.call.limits import Limits, Refusal
from server.call.session import Session
from server.main import app
from server.records.usage import Usage

NOW = datetime.now().astimezone()
YESTERDAY = NOW - timedelta(days=1)
ONE_DOLLAR = 100  # web searches
client = TestClient(app)


@pytest.fixture(autouse=True)
def limits(services):
    services.limits = Limits(max_calls=1, max_dollars_per_day=1)
    return services.limits


def press_start(ws):
    """What the page gets for it."""
    ws.send_json({"type": "start"})
    ws.send_json({"type": "ping", "t": 1})
    messages = []
    while (message := ws.receive_json())["type"] != "pong":
        messages.append(message)
    return messages


def press_stop(ws):
    ws.send_json({"type": "stop", "heard_seconds": 0})
    while ws.receive_json() != {"type": "state", "state": "listening"}:
        pass


def refuse(reason):
    return [{"type": "call_ended", "reason": reason}]


def save_call(day, web_searches):
    usage = {**vars(Usage()), "web_searches": web_searches}
    Path("calls").mkdir(exist_ok=True)
    path = Path("calls") / f"{day:%Y-%m-%d_%H-%M-%S-%f}_{web_searches}.json"
    path.write_text(json.dumps({"seconds": 60.0, "usage": usage}))


def test_one_call_too_many_is_refused_until_another_one_stops():
    """Before Start, the open second page takes no place."""
    with (
        client.websocket_connect("/ws") as first,
        client.websocket_connect("/ws") as second,
    ):
        assert press_start(first) == []
        assert press_start(second) == refuse("too_many_calls")
        press_stop(first)
        assert press_start(second) == []


def test_a_closed_page_frees_its_place(limits):
    for _ in range(3):
        with client.websocket_connect("/ws") as ws:
            assert press_start(ws) == []
        assert limits.running == {}


def test_a_second_start_of_the_same_call_is_not_refused():
    with client.websocket_connect("/ws") as ws:
        assert press_start(ws) == []
        assert press_start(ws) == []


@pytest.mark.asyncio
async def test_a_call_that_ends_by_itself_frees_its_place(ending, browser, limits):  # noqa: F811
    assert limits.find_refusal() is Refusal.TOO_MANY_CALLS
    await finish_reply(ending, browser)
    await browser.wait_for("call_ended")
    assert limits.find_refusal() is None


def test_a_refused_call_starts_nothing(limits, monkeypatch):
    def fail(session):
        raise AssertionError("It started.")

    monkeypatch.setattr(Session, "start", fail)
    monkeypatch.setattr(Session, "greet", fail)
    limits.max_calls = 0
    with client.websocket_connect("/ws") as ws:
        assert press_start(ws) == refuse("too_many_calls")
    assert not Path("calls").exists()


def test_a_running_call_counts_and_may_finish(limits):
    limits.max_calls = 2
    usage = Usage()
    limits.start_call("first", NOW, usage)
    with client.websocket_connect("/ws") as ws:
        assert press_start(ws) == []
        usage.web_searches = ONE_DOLLAR
        assert len(limits.running) == 2
        press_stop(ws)
        assert press_start(ws) == refuse("spending_limit")


def test_the_cost_stays_after_the_end_of_a_call(limits):
    limits.start_call("first", NOW, Usage(web_searches=ONE_DOLLAR // 2))
    limits.end_call("first")
    assert limits.find_refusal() is None
    limits.start_call("second", NOW, Usage(web_searches=ONE_DOLLAR // 2))
    limits.end_call("second")
    assert limits.find_refusal() is Refusal.SPENDING_LIMIT


def test_the_calls_of_yesterday_do_not_count(limits):
    save_call(YESTERDAY, ONE_DOLLAR)
    limits.add_saved_calls(Path("calls"))
    limits.start_call("late", YESTERDAY, Usage(web_searches=ONE_DOLLAR))
    assert limits.get_spent_today() == 0
    limits.end_call("late")
    assert limits.find_refusal() is None


def test_after_a_restart_the_saved_calls_of_today_count(limits):
    save_call(NOW, ONE_DOLLAR - 1)
    (Path("calls") / f"{NOW:%Y-%m-%d}_broken.json").write_text("{")
    limits.add_saved_calls(Path("calls"))
    assert limits.get_spent_today() == pytest.approx(0.99)
    assert limits.find_refusal() is None

    restarted = Limits(max_calls=1, max_dollars_per_day=0.99)
    restarted.add_saved_calls(Path("calls"))
    assert restarted.find_refusal() is Refusal.SPENDING_LIMIT


def test_without_saved_calls_the_day_starts_at_zero(limits):
    limits.add_saved_calls(Path("calls"))
    assert limits.get_spent_today() == 0
