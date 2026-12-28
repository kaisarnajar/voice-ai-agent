import math
import random
from array import array

import pytest

from benchmarks.caller import QUESTION_FILE, read_sound, split_into_frames
from server.audio import MIC_RATE, ms_to_bytes, ms_to_samples
from server.hearing.vad import SilenceStopwatch

QUESTION = read_sound(QUESTION_FILE)


class RecordingClock:
    def __init__(self):
        self.seconds = 0.0

    def __call__(self):
        return self.seconds


@pytest.fixture
def clock():
    return RecordingClock()


@pytest.fixture
def stopwatch(clock):
    return SilenceStopwatch(clock)


def make_silence(ms):
    return bytes(ms_to_bytes(ms, MIC_RATE))


def make_noise():
    chance = random.Random(1)  # always the same noise
    samples = [int(chance.gauss(0, 6000)) for _ in range(ms_to_samples(3000, MIC_RATE))]
    return array("h", samples).tobytes()


def make_tone():
    samples = [
        int(8000 * math.sin(2 * math.pi * 440 * number / MIC_RATE))
        for number in range(ms_to_samples(3000, MIC_RATE))
    ]
    return array("h", samples).tobytes()


def play(stopwatch, clock, sound):
    for frame in split_into_frames(sound):
        clock.seconds += 0.02
        stopwatch.add(frame)


def test_it_counts_from_the_last_voice(stopwatch, clock):
    play(stopwatch, clock, QUESTION)
    after_the_question = stopwatch.read_ms()
    assert 0 <= after_the_question < 500  # the recording ends with a short silence

    play(stopwatch, clock, make_silence(1000))
    assert stopwatch.read_ms() == pytest.approx(after_the_question + 1000)


def test_a_pause_starts_again_when_the_voice_goes_on(stopwatch, clock):
    play(stopwatch, clock, QUESTION + make_silence(1000))
    play(stopwatch, clock, QUESTION)
    assert stopwatch.read_ms() < 500


@pytest.mark.parametrize("sound", [make_silence(3000), make_noise(), make_tone()])
def test_without_a_voice_it_is_unknown(stopwatch, clock, sound):
    play(stopwatch, clock, sound)
    assert stopwatch.read_ms() is None


def test_a_voice_from_long_ago_does_not_count(stopwatch, clock):
    play(stopwatch, clock, QUESTION)
    clock.seconds += 10
    assert stopwatch.read_ms() is None


def test_after_a_reset_it_is_unknown(stopwatch, clock):
    play(stopwatch, clock, QUESTION)
    stopwatch.reset()
    assert stopwatch.read_ms() is None
