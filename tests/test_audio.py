"""Tests for the audio constants and conversions."""

import pytest

from server import audio


def test_microphone_frame_size():
    assert audio.FRAME_SAMPLES == 320
    assert audio.FRAME_BYTES == 640


@pytest.mark.parametrize(
    ("ms", "rate", "size"),
    [
        (20, audio.MIC_RATE, 640),
        (32, audio.MIC_RATE, 1024),  # one Silero chunk
        (80, audio.MIC_RATE, 2560),  # one Flux chunk
        (1000, audio.MIC_RATE, 32_000),
        (1, audio.TTS_RATE, 48),
    ],
)
def test_ms_and_bytes_convert_both_ways(ms, rate, size):
    assert audio.ms_to_bytes(ms, rate) == size
    assert audio.bytes_to_ms(size, rate) == ms
