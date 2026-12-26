import asyncio
import json
import time
import wave

import pytest

from benchmarks.simulate import (
    QUESTION_FILE,
    CallError,
    ask,
    call,
    read_sound,
    split_into_frames,
    stay_silent,
)

ANSWER = [
    json.dumps({"type": "stats", "frames": 5, "bytes": 3200}),
    json.dumps({"type": "question", "text": "Hello?"}),
    json.dumps({"type": "sentence", "text": "Hi."}),
    json.dumps({"type": "audio_start", "sample_rate": 24000}),
    bytes(4),
    json.dumps({"type": "sentence", "text": "How are you?"}),
    bytes(4),
    json.dumps({"type": "turn_done", "marks": {"stt_done": 10}}),
]


class FakeConnection:
    def __init__(self, replies):
        self.replies = list(replies)
        self.sent = []

    async def send(self, data):
        self.sent.append(data)

    async def recv(self):
        return self.replies.pop(0)


def write_wav(path, rate):
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(bytes(100))


def test_the_last_frame_is_filled_with_silence():
    frames = split_into_frames(b"\1" * 700)
    assert [len(frame) for frame in frames] == [640, 640]
    assert frames[1] == b"\1" * 60 + bytes(580)


def test_our_own_question_can_be_read():
    assert len(read_sound(QUESTION_FILE)) > 0


def test_a_wrong_file_is_explained(tmp_path):
    wrong_rate = tmp_path / "wrong.wav"
    write_wav(wrong_rate, rate=44_100)
    with pytest.raises(CallError, match="must be 16-bit"):
        read_sound(wrong_rate)
    with pytest.raises(CallError, match="Cannot read"):
        read_sound(tmp_path / "missing.wav")


@pytest.mark.asyncio
async def test_it_speaks_in_real_time_and_returns_the_reply():
    ws = FakeConnection(ANSWER)
    start = time.perf_counter()
    reply = await ask(ws, b"\1" * 640 * 5)
    seconds = time.perf_counter() - start

    assert seconds >= 0.1  # five frames of 20 ms
    assert ws.sent[:5] == [b"\1" * 640] * 5

    assert (reply.question, reply.answer) == ("Hello?", "Hi. How are you?")
    assert reply.marks == {"stt_done": 10}
    assert 0 < reply.delay_ms < 100  # the time we spoke is not counted


@pytest.mark.asyncio
async def test_it_stays_silent_after_the_question():
    ws = FakeConnection([])
    silence = asyncio.create_task(stay_silent(ws))
    await asyncio.sleep(0.05)
    silence.cancel()
    assert len(ws.sent) >= 2
    assert set(ws.sent) == {bytes(640)}


@pytest.mark.asyncio
async def test_a_failed_turn_is_an_error():
    failed = json.dumps({"type": "turn_failed", "message": "Deepgram took too long."})
    with pytest.raises(CallError, match="Deepgram took too long"):
        await ask(FakeConnection([failed]), bytes(640))


@pytest.mark.asyncio
async def test_a_missing_server_is_explained():
    with pytest.raises(CallError, match="Start it first"):
        await call("ws://localhost:1/ws", bytes(640))
