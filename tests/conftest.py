import asyncio
from contextlib import asynccontextmanager
from itertools import count

import pytest

from server.call.conversation import Conversation
from server.call.session import Session
from server.hearing.flux import FluxEvent, TurnChange
from server.main import app
from server.records.trace import Trace
from server.services import Services
from server.speaking.canned import CannedAudio
from server.tools.timers import Timers
from server.tools.toolbox import create_tools
from server.tools.workspace import Workspace

SILENCE_MS = 700
PAGE_ADDRESS = "http://localhost:3000"


class StandInFlux:
    def __init__(self, stand_in):
        self.stand_in = stand_in

    @asynccontextmanager
    async def open_stream(self):
        yield StandInFluxStream(self.stand_in)


class StandInFluxStream:
    def __init__(self, stand_in):
        self.stand_in = stand_in
        self.is_in_turn = False
        self.events = asyncio.Queue()

    async def send_audio(self, frame):
        has_voice = any(frame)
        if has_voice and not self.is_in_turn:
            self.is_in_turn = True
            await self.events.put(FluxEvent(TurnChange.STARTED, "Hel"))
        if not has_voice and self.is_in_turn:
            await self.end_turn()

    async def end_turn(self):
        self.is_in_turn = False
        await self.events.put(FluxEvent(TurnChange.ENDED, self.stand_in.question))

    async def listen(self):
        if self.stand_in.hear_error:
            raise self.stand_in.hear_error
        while True:
            yield await self.events.get()


class StandInSpeech:
    def __init__(self, error, is_silent):
        self.error = error
        self.is_silent = is_silent
        self.sentence_ends = []
        self.sounds = asyncio.Queue()

    async def speak(self, sentence):
        if not self.is_silent:
            await self.sounds.put(sentence.encode())  # the "sound" is the text itself

    async def finish(self):
        await self.sounds.put(None)

    async def listen(self):
        if self.error:
            raise self.error
        while (sound := await self.sounds.get()) is not None:
            yield sound
            self.sentence_ends.append(len(self.sentence_ends) + 1.0)  # 1 second each


class StandIn:
    def __init__(self):
        self.question = "Hello?"
        self.hear_error = None
        self.speak_error = None
        self.is_silent = False
        self.requests = []
        self.is_speech_open = False
        self.sound_settings = {}

    async def stream_reply(self, request):
        self.requests.append(request.messages)
        yield "Answer to: "
        yield request.messages[-1]["content"]

    async def summarize(self, messages, older_summary=""):
        return "A summary."

    async def warm_up(self):
        pass

    def count_in(self, usage):
        return self

    @asynccontextmanager
    async def open_stream(self):
        self.is_speech_open = True
        try:
            yield StandInSpeech(self.speak_error, self.is_silent)
        finally:
            self.is_speech_open = False


class StandInWeather:
    async def get_weather(self, city):
        return {"city": city, "sky": "clear sky"}


class StandInWeb:
    async def search(self, question):
        source = {"title": "Tea News", "url": "https://tea.example/news"}
        return {"answer": "Tea is popular.", "sources": [source]}

    async def read_page(self, url, question):
        return {"answer": "Tea is green.", "url": url}

    def count_in(self, usage):
        return self


class StandInPage:
    def __init__(self):
        self.events = []
        self.activities = []
        self.marks = None
        self.answer_marks = None
        self.has_sound = asyncio.Event()
        self.seconds_left = 0.0

    def read_seconds_left(self):
        return self.seconds_left

    async def show_activity(self, text):
        self.activities.append(text)

    async def show_question(self, text):
        self.events.append(("question", text))

    async def show_sentence(self, text):
        self.events.append(("sentence", text))

    async def start_sound(self, reply_id, marks):
        self.marks = dict(marks)  # as they are now
        self.events.append(("start_sound",))

    async def start_answer(self, marks):
        self.answer_marks = dict(marks)

    async def play(self, reply_id, piece):
        self.events.append(("play", piece))
        self.has_sound.set()


class StandInBrowser:
    def __init__(self):
        self.messages = []
        self.sounds = []
        self.changed = asyncio.Event()

    async def send_json(self, message):
        self.messages.append(message)
        self.changed.set()

    async def send_bytes(self, sound):
        self.sounds.append(sound)

    async def wait_for(self, message_type):
        async with asyncio.timeout(1):
            while True:
                for message in self.messages:
                    if message["type"] == message_type:
                        return message
                self.changed.clear()
                await self.changed.wait()


@pytest.fixture
def stand_in():
    return StandIn()


@pytest.fixture
def services(stand_in):
    return Services(
        StandInFlux(stand_in),
        stand_in,
        stand_in,
        CannedAudio(stand_in),
        StandInWeather(),
        StandInWeb(),
    )


@pytest.fixture
def workspace(tmp_path):
    return Workspace(tmp_path / "workspace")


@pytest.fixture
def page():
    return StandInPage()


@pytest.fixture
def browser():
    return StandInBrowser()


@pytest.fixture
def session(browser, services):
    return Session(browser, services)


@pytest.fixture
def conversation(services):
    return Conversation(services, create_tools(services, Timers(None), print))


@pytest.fixture
def ask(conversation, page, stand_in):
    reply_ids = count(1)

    async def run():
        trace = Trace(turn_id=next(reply_ids))
        trace.include_silence(SILENCE_MS)
        await conversation.run_turn(stand_in.question, page, trace)
        return trace

    return run


@pytest.fixture
def reply_with(stand_in, monkeypatch):
    """Each list is one answer of the language model."""

    def use(*replies):
        remaining = list(replies)

        async def stream_reply(request):
            stand_in.requests.append(request.messages)
            for piece in remaining.pop(0):
                yield piece

        monkeypatch.setattr(stand_in, "stream_reply", stream_reply)

    return use


@pytest.fixture(autouse=True)
def no_greeting(monkeypatch):
    """So that the first turn of a test is its own. test_greeting.py replaces this."""

    async def stay_quiet(session):
        pass

    monkeypatch.setattr(Session, "greet", stay_quiet)


@pytest.fixture(autouse=True)
def safe_server(services, monkeypatch, tmp_path):
    """No test may call the real services or write to our own traces.jsonl."""
    monkeypatch.setattr(app.state, "services", services, raising=False)
    monkeypatch.setattr(app.state, "allowed_pages", [PAGE_ADDRESS], raising=False)
    monkeypatch.chdir(tmp_path)
