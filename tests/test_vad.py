"""Tests for hearing speech. They use the real model, which needs no internet."""

import math
import random
from array import array

import pytest

from benchmarks.simulate import QUESTION_FILE, read_sound, split_into_frames
from server.audio import MIC_RATE, ms_to_bytes, ms_to_samples
from server.vad import SpeechDetector, SpeechEnded, SpeechStarted

QUESTION = read_sound(QUESTION_FILE)
# The silence is counted in steps of 32 ms, so it is a little more than 700.
STARTED_AND_ENDED = [SpeechStarted(), SpeechEnded(silence_ms=704)]


def make_silence(ms):
    return bytes(ms_to_bytes(ms, MIC_RATE))


def make_noise():
    """Three seconds of loud noise, like strong wind."""
    chance = random.Random(1)  # always the same noise
    samples = [int(chance.gauss(0, 6000)) for _ in range(ms_to_samples(3000, MIC_RATE))]
    return array("h", samples).tobytes()


def make_tone():
    """Three seconds of a loud beep."""
    samples = [
        int(8000 * math.sin(2 * math.pi * 440 * number / MIC_RATE))
        for number in range(ms_to_samples(3000, MIC_RATE))
    ]
    return array("h", samples).tobytes()


def listen(detector, sound):
    """Send the sound in 20 ms frames, like the browser does."""
    events = []
    for frame in split_into_frames(sound):
        events += detector.add(frame)
    return events


def test_a_question_gives_one_start_and_one_end():
    sound = make_silence(500) + QUESTION + make_silence(1000)
    assert listen(SpeechDetector(), sound) == STARTED_AND_ENDED


def test_the_start_is_noticed_at_once():
    detector = SpeechDetector()
    assert listen(detector, make_silence(500)) == []
    first_part = QUESTION[: ms_to_bytes(200, MIC_RATE)]
    assert listen(detector, first_part) == [SpeechStarted()]


@pytest.mark.parametrize("sound", [make_silence(3000), make_noise(), make_tone()])
def test_sound_without_a_voice_gives_nothing(sound):
    assert listen(SpeechDetector(), sound) == []


def test_a_short_pause_does_not_end_the_speech():
    sound = QUESTION + make_silence(300) + QUESTION + make_silence(1000)
    assert listen(SpeechDetector(), sound) == STARTED_AND_ENDED


def test_a_long_pause_cuts_the_speech_in_two():
    sound = QUESTION + make_silence(1000) + QUESTION + make_silence(1000)
    assert listen(SpeechDetector(), sound) == STARTED_AND_ENDED * 2


def test_after_a_reset_it_waits_for_new_speech():
    detector = SpeechDetector()
    assert listen(detector, QUESTION) == [SpeechStarted()]
    detector.reset()
    assert listen(detector, make_silence(1000)) == []
    assert listen(detector, QUESTION) == [SpeechStarted()]
