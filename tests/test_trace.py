import json

from server.trace import Trace


class FakeClock:
    def __init__(self):
        self.seconds = 100.0

    def __call__(self):
        return self.seconds

    def wait(self, seconds):
        self.seconds += seconds


def test_a_mark_can_be_in_the_future():
    trace = Trace(turn_id=1, clock=lambda: 100.0)
    trace.mark("answer_audio", seconds_from_now=1.5)
    assert trace.marks == {"answer_audio": 1500}


def test_marks_count_from_the_start_of_the_turn():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)

    clock.wait(0.25)
    trace.mark("first_words")
    clock.wait(1.5)
    trace.mark("llm_done")

    assert trace.marks == {"first_words": 250, "llm_done": 1750}


def test_the_silence_is_part_of_the_wait():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)
    trace.include_silence(700)
    clock.wait(0.5)
    trace.mark("first_words")

    assert trace.marks == {"end_noticed": 700, "first_words": 1200}


def test_mark_first_keeps_the_first_time():
    clock = FakeClock()
    trace = Trace(turn_id=1, clock=clock)
    clock.wait(1)
    trace.mark_first("first_words")
    clock.wait(1)
    trace.mark_first("first_words")

    assert trace.marks == {"first_words": 1000}


def test_each_turn_is_saved_as_one_line(tmp_path):
    path = tmp_path / "traces.jsonl"
    clock = FakeClock()

    finished = Trace(turn_id=1, clock=clock)
    clock.wait(0.25)
    finished.mark("first_words")
    finished.save("done", path)

    failed = Trace(turn_id=2, clock=clock)
    failed.save("error", path)

    lines = path.read_text().splitlines()
    assert [json.loads(line) for line in lines] == [
        {"turn_id": 1, "status": "done", "marks": {"first_words": 250}},
        {"turn_id": 2, "status": "error", "marks": {}},
    ]


def test_the_real_clock_works():
    trace = Trace(turn_id=1)
    trace.mark("first")
    trace.mark("second")
    assert 0 <= trace.marks["first"] <= trace.marks["second"]
