from server.records.trace import Trace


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


def test_the_real_clock_works():
    trace = Trace(turn_id=1)
    trace.mark("first")
    trace.mark("second")
    assert 0 <= trace.marks["first"] <= trace.marks["second"]
