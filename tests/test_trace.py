"""Tests for the time marks of one turn."""

import json

from server.trace import Trace


class FakeClock:
    """A clock that moves only when the test tells it to."""

    def __init__(self):
        self.seconds = 100.0

    def __call__(self):
        return self.seconds

    def wait(self, seconds):
        self.seconds += seconds


def test_marks_count_from_the_start_of_the_turn():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)

    clock.wait(0.25)
    trace.mark("stt_done")
    clock.wait(1.5)
    trace.mark("llm_done")

    assert trace.marks == {"stt_done": 250, "llm_done": 1750}


def test_mark_first_keeps_the_first_time():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)
    clock.wait(1)
    trace.mark_first("first_words")
    clock.wait(1)
    trace.mark_first("first_words")

    assert trace.marks == {"first_words": 1000}


def test_duration_is_the_time_between_two_marks():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)

    clock.wait(0.25)
    trace.mark("stt_done")
    clock.wait(1.5)
    trace.mark("llm_done")

    assert trace.duration("stt_done", "llm_done") == 1500


def test_each_turn_is_saved_as_one_line(tmp_path):
    path = tmp_path / "traces.jsonl"
    clock = FakeClock()

    finished = Trace(turn_id=1, clock=clock)
    clock.wait(0.25)
    finished.mark("stt_done")
    finished.save("done", path)

    failed = Trace(turn_id=2, clock=clock)
    failed.save("error", path)

    lines = path.read_text().splitlines()
    assert [json.loads(line) for line in lines] == [
        {"turn_id": 1, "status": "done", "marks": {"stt_done": 250}},
        {"turn_id": 2, "status": "error", "marks": {}},
    ]


def test_the_real_clock_works():
    trace = Trace(turn_id=1)
    trace.mark("first")
    trace.mark("second")
    assert trace.duration("first", "second") >= 0
