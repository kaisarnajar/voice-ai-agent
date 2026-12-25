"""Things that several test files share. Pytest loads this file by itself."""

import asyncio
from contextlib import asynccontextmanager

import pytest

from server.main import app
from server.pipeline import Conversation
from server.services import Services


class StandInSpeech:
    """Plays the connection to Deepgram. The "sound" is the text itself."""

    def __init__(self, error, is_silent):
        self.error = error
        self.is_silent = is_silent
        self.sounds = asyncio.Queue()

    async def speak(self, sentence):
        if not self.is_silent:
            await self.sounds.put(sentence.encode())

    async def finish(self):
        await self.sounds.put(None)

    async def listen(self):
        if self.error:
            raise self.error
        while (sound := await self.sounds.get()) is not None:
            yield sound


class StandIn:
    """Plays all three services, and remembers what the language model got."""

    def __init__(self):
        self.question = "Hello?"
        self.speak_error = None
        self.is_silent = False
        self.requests = []
        self.is_speech_open = False

    async def transcribe(self, audio):
        return self.question

    async def stream_reply(self, messages):
        self.requests.append(messages)
        yield "Answer to: "
        yield messages[-1]["content"]

    @asynccontextmanager
    async def open_stream(self):
        self.is_speech_open = True
        try:
            yield StandInSpeech(self.speak_error, self.is_silent)
        finally:
            self.is_speech_open = False


class StandInPage:
    """Remembers everything that the page gets, in order."""

    def __init__(self):
        self.events = []
        self.marks = None
        self.has_sound = asyncio.Event()

    async def show_question(self, text):
        self.events.append(("question", text))

    async def show_sentence(self, text):
        self.events.append(("sentence", text))

    async def start_sound(self, marks):
        self.marks = dict(marks)  # as they are now
        self.events.append(("start_sound",))

    async def play(self, piece):
        self.events.append(("play", piece))
        self.has_sound.set()


@pytest.fixture
def stand_in():
    return StandIn()


@pytest.fixture
def services(stand_in):
    return Services(stand_in, stand_in, stand_in)


@pytest.fixture
def page():
    return StandInPage()


@pytest.fixture
def conversation(services, tmp_path):
    return Conversation(services, tmp_path / "traces.jsonl")


@pytest.fixture(autouse=True)
def safe_server(services, monkeypatch, tmp_path):
    """No test may call the real services or write to our own traces.jsonl."""
    monkeypatch.setattr(app.state, "services", services, raising=False)
    monkeypatch.chdir(tmp_path)
