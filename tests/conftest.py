"""Things that several test files share. Pytest loads this file by itself."""

import pytest

from server.main import app
from server.services import Services

SOUND = bytes([1, 2, 3, 4])


class StandIn:
    """Plays all three services, and remembers what the language model got."""

    def __init__(self):
        self.question = "Hello?"
        self.speak_error = None
        self.requests = []

    async def transcribe(self, audio):
        return self.question

    async def reply(self, messages):
        self.requests.append(messages)
        return f"Answer to: {messages[-1]['content']}"

    async def speak(self, text):
        if self.speak_error:
            raise self.speak_error
        return SOUND


@pytest.fixture
def stand_in():
    return StandIn()


@pytest.fixture
def services(stand_in):
    return Services(stand_in, stand_in, stand_in)


@pytest.fixture(autouse=True)
def safe_server(services, monkeypatch, tmp_path):
    """No test may call the real services or write to our own traces.jsonl."""
    monkeypatch.setattr(app.state, "services", services, raising=False)
    monkeypatch.chdir(tmp_path)
