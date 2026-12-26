import asyncio
from contextlib import asynccontextmanager

import pytest

from server.main import app
from server.pipeline import Conversation
from server.services import Services
from server.session import Session
from server.speech import LiveSpeech
from server.stt import Transcript


class StandInHearing:
    def __init__(self, stand_in):
        self.stand_in = stand_in

    @asynccontextmanager
    async def open_stream(self):
        yield StandInTranscript(self.stand_in)


class StandInTranscript:
    def __init__(self, stand_in):
        self.stand_in = stand_in
        self.texts = asyncio.Queue()

    async def send_audio(self, frame):
        self.stand_in.frames.append(frame)
        if len(self.stand_in.frames) == 1:
            await self.texts.put(Transcript("Hel", is_final=False))

    async def finish(self):
        await self.texts.put(Transcript(self.stand_in.question, is_final=True))
        await self.texts.put(None)

    async def listen(self):
        if self.stand_in.hear_error:
            raise self.stand_in.hear_error
        while (text := await self.texts.get()) is not None:
            yield text


class StandInFlux:
    @asynccontextmanager
    async def open_stream(self):
        yield self

    async def send_audio(self, sound):
        pass

    async def listen(self):
        await asyncio.sleep(60)
        yield


class StandInSpeech:
    def __init__(self, error, is_silent):
        self.error = error
        self.is_silent = is_silent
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


class StandIn:
    def __init__(self):
        self.question = "Hello?"
        self.frames = []
        self.hear_error = None
        self.speak_error = None
        self.is_silent = False
        self.requests = []
        self.is_speech_open = False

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
    def __init__(self):
        self.events = []
        self.live_texts = []
        self.marks = None
        self.has_sound = asyncio.Event()

    async def show_live_text(self, sure, guess):
        self.live_texts.append((sure, guess))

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


class StandInBrowser:
    def __init__(self):
        self.messages = []
        self.changed = asyncio.Event()

    async def send_json(self, message):
        self.messages.append(message)
        self.changed.set()

    async def send_bytes(self, sound):
        pass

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
    return Services(StandInHearing(stand_in), stand_in, stand_in, StandInFlux())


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
def conversation(services, tmp_path):
    return Conversation(services, tmp_path / "traces.jsonl")


@pytest.fixture
def ask(conversation, page):
    async def run():
        speech = LiveSpeech()
        speech.add(bytes(640))
        speech.finish()
        return await conversation.run_turn(speech, page)

    return run


@pytest.fixture(autouse=True)
def safe_server(services, monkeypatch, tmp_path):
    """No test may call the real services or write to our own traces.jsonl."""
    monkeypatch.setattr(app.state, "services", services, raising=False)
    monkeypatch.chdir(tmp_path)
