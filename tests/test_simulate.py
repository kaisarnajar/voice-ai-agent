import asyncio
import json
import time
import wave

import pytest

from benchmarks import caller
from benchmarks.caller import (
    QUESTION_FILE,
    CallError,
    Interrupter,
    Overlap,
    call,
    hear_greeting,
    read_sound,
    split_into_frames,
    stay_silent,
    talk,
    wait_for_end,
)

ANSWER = [
    json.dumps({"type": "stats", "frames": 5, "bytes": 3200}),
    json.dumps({"type": "question", "text": "Hello?"}),
    json.dumps({"type": "sentence", "text": "Hi."}),
    json.dumps({"type": "audio_start", "reply_id": 1, "sample_rate": 24000}),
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
    [reply] = await talk(ws, [b"\1" * 640 * 5])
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
        await talk(FakeConnection([failed]), [bytes(640)])


@pytest.mark.asyncio
async def test_a_missing_server_is_explained():
    with pytest.raises(CallError, match="Start it first"):
        await call("ws://localhost:1/ws", None)


QUESTION = b"\1" * 640
WORDS = b"\2" * 640
LISTENING = {"type": "state", "state": "listening"}
SECOND_ANSWER = [
    {"type": "stop_playback", "reply_id": 1},
    {"type": "question", "text": "What about Mars?"},
    {"type": "sentence", "text": "Mars is red."},
    {"type": "sentence", "text": "It is cold."},
    {"type": "turn_done", "reply_id": 2},
]


class FakeServer:
    """Answers with some sound, and then reacts to the words over it."""

    def __init__(self, sound_seconds, reaction):
        self.sound = bytes(4 + int(sound_seconds * 48_000))
        self.reaction = reaction
        self.waiting = asyncio.Queue()
        self.reports = []

    async def send(self, data):
        if data == QUESTION:
            self.push({"type": "audio_start", "reply_id": 1})
            self.waiting.put_nowait(self.sound)
            self.push({"type": "turn_done", "reply_id": 1})
        if data == WORDS:
            for message in self.reaction:
                self.push(message)
        if isinstance(data, str):
            report = json.loads(data)
            self.reports.append(report)
            if report["type"] == "playback_done":
                self.push(LISTENING)

    def push(self, message):
        self.waiting.put_nowait(json.dumps(message))

    async def recv(self):
        async with asyncio.timeout(2):
            return await self.waiting.get()


async def interrupt(server, wait_seconds=0.1):
    return await Interrupter(server, QUESTION, WORDS, wait_seconds).run()


@pytest.mark.asyncio
async def test_a_new_question_over_the_answer_is_measured():
    server = FakeServer(sound_seconds=5, reaction=[{"type": "pause"}, *SECOND_ANSWER])
    result = await interrupt(server)

    assert 0 < result.paused_after_ms <= result.stopped_after_ms < 200
    assert result.next_question == "What about Mars?"
    assert result.next_answer == "Mars is red. It is cold."

    [report] = server.reports
    assert report["type"] == "playback_stopped"
    assert report["reply_id"] == 1
    assert 0.1 <= report["heard_seconds"] < 0.4


@pytest.mark.asyncio
async def test_an_answer_that_goes_on_is_played_to_its_end():
    server = FakeServer(sound_seconds=0.3, reaction=[])
    start = time.perf_counter()
    assert await interrupt(server) == Overlap()
    assert time.perf_counter() - start >= 0.3
    assert server.reports == [{"type": "playback_done", "reply_id": 1}]


@pytest.mark.asyncio
async def test_a_stop_without_a_new_question_ends_the_call():
    stop = {"type": "stop_playback", "reply_id": 1}
    result = await interrupt(FakeServer(sound_seconds=5, reaction=[stop, LISTENING]))
    assert result.stopped_after_ms is not None
    assert result.next_question == ""


@pytest.mark.asyncio
async def test_an_answer_that_is_too_short_is_explained():
    with pytest.raises(CallError, match="Use a smaller --after"):
        await interrupt(FakeServer(sound_seconds=0.1, reaction=[]), wait_seconds=1)


class ConversationServer:
    """Answers each question with a little sound, and notes what it hears."""

    def __init__(self, sound_seconds):
        self.sound = bytes(4 + int(sound_seconds * 48_000))
        self.waiting = asyncio.Queue()
        self.heard = []

    async def send(self, data):
        if isinstance(data, str):
            self.heard.append(json.loads(data)["type"])
        elif any(data):
            text = f"Question {data[0]}"
            self.heard.append(text)
            self.push({"type": "question", "text": text})
            self.push({"type": "audio_start", "reply_id": data[0]})
            self.waiting.put_nowait(self.sound)
            self.push({"type": "turn_done", "marks": {"first_audio": data[0]}})

    def push(self, message):
        self.waiting.put_nowait(json.dumps(message))

    async def recv(self):
        async with asyncio.timeout(2):
            return await self.waiting.get()


@pytest.mark.asyncio
async def test_a_follow_up_waits_for_the_end_of_the_answer():
    server = ConversationServer(sound_seconds=0.2)
    start = time.perf_counter()
    replies = await talk(server, [QUESTION, WORDS])
    seconds = time.perf_counter() - start

    assert server.heard == ["Question 1", "playback_done", "Question 2"]
    assert [reply.question for reply in replies] == ["Question 1", "Question 2"]
    assert [reply.marks["first_audio"] for reply in replies] == [1, 2]
    assert all(0 <= reply.delay_ms < 100 for reply in replies)
    assert seconds >= 0.7  # the answer, and half a second between the turns


@pytest.mark.asyncio
async def test_the_greeting_is_heard_before_the_first_question():
    server = ConversationServer(sound_seconds=0.2)
    server.push({"type": "question", "text": ""})
    server.push({"type": "audio_start", "reply_id": 1})
    server.waiting.put_nowait(server.sound)
    server.push({"type": "turn_done", "marks": {}})

    start = time.perf_counter()
    await hear_greeting(server)
    assert time.perf_counter() - start >= 0.7  # the greeting, and half a second

    [reply] = await talk(server, [QUESTION])
    assert server.heard == ["playback_done", "Question 1"]
    assert reply.question == "Question 1"
    assert 0 <= reply.delay_ms < 100


@pytest.mark.asyncio
async def test_a_silent_call_shows_each_line_and_the_end():
    lines = [
        {"type": "sentence", "text": "Are you still there?"},
        {"type": "sentence", "text": "Goodbye!"},
        {"type": "call_ended", "reason": "silence"},
    ]
    moments = await wait_for_end(FakeConnection(map(json.dumps, lines)))
    assert [moment.text for moment in moments] == [
        "Are you still there?",
        "Goodbye!",
        "The end: silence",
    ]


@pytest.mark.asyncio
async def test_a_silent_call_that_never_ends_is_an_error(monkeypatch):
    monkeypatch.setattr(caller, "LONGEST_SILENCE", 0.05)
    server = FakeServer(sound_seconds=0, reaction=[])
    with pytest.raises(CallError, match="did not end the call"):
        await wait_for_end(server)
