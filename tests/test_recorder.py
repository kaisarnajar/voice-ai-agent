"""Tests for keeping the user's speech."""

from server.recorder import MAX_RECORDING_BYTES, Recorder

FRAME = bytes(640)


def test_only_sound_between_start_and_finish_is_kept():
    recorder = Recorder()
    recorder.add(b"before")
    recorder.start()
    recorder.add(b"one")
    recorder.add(b"two")
    assert recorder.finish() == b"onetwo"

    recorder.add(b"after")
    recorder.start()
    assert recorder.finish() == b""


def test_a_very_long_recording_stops_growing():
    recorder = Recorder()
    recorder.start()
    for _ in range(3100):  # 62 seconds
        recorder.add(FRAME)
    assert len(recorder.finish()) == MAX_RECORDING_BYTES
