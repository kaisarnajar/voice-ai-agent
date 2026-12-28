import asyncio
import time
from types import SimpleNamespace

import pytest
import pytest_asyncio
from local_deepgram import wait_until
from test_claude import INSTRUCTIONS, QUESTION, make_end, make_start, make_text

from server.thinking.claude import ClaudeLanguageModel, create_client
from server.thinking.llm import LLMRequest
from server.thinking.speculation import Draft


class LocalAnthropic:
    def __init__(self):
        self.connections = 0
        self.requests = 0
        self.closes_after_answer = False
        self.unfinished_answer = None  # then the rest of it never comes
        self.closed_by_client = asyncio.Event()

    async def answer(self, reader, writer):
        self.connections += 1
        body = (make_start() + make_text("Paris.") + make_end()).encode()
        head = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n"
        while await self.read_request(reader):
            self.requests += 1
            if self.unfinished_answer is not None:
                writer.write(self.unfinished_answer)
                continue
            writer.write(head.encode() + body)
            if self.closes_after_answer:
                break
        self.closed_by_client.set()
        writer.close()

    async def read_request(self, reader):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
        except asyncio.IncompleteReadError:
            return False  # the client has closed the connection
        lengths = [
            int(line.split(b":")[1])
            for line in head.lower().splitlines()
            if line.startswith(b"content-length:")
        ]
        await reader.readexactly(sum(lengths))  # a GET request has no body
        return True


@pytest_asyncio.fixture
async def local_anthropic(monkeypatch):
    local = LocalAnthropic()
    server = await asyncio.start_server(local.answer, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{port}")
    yield local
    server.close()


async def ask_twice(monkeypatch, seconds_between):
    async with create_client("test-key") as client:
        model = ClaudeLanguageModel("test-model", client.with_options(max_retries=0))
        request = LLMRequest(INSTRUCTIONS, QUESTION, [], True)
        first = [piece async for piece in model.stream_reply(request)]
        await asyncio.sleep(0.01)
        later = SimpleNamespace(monotonic=lambda: time.monotonic() + seconds_between)
        monkeypatch.setattr("httpcore2._async.http11.time", later)
        second = [piece async for piece in model.stream_reply(request)]
    assert first == second == ["Paris."]


@pytest.mark.asyncio
@pytest.mark.parametrize(("seconds", "connections"), [(30, 1), (240, 1), (600, 2)])
async def test_a_pause_keeps_the_connection(
    local_anthropic, monkeypatch, seconds, connections
):
    await ask_twice(monkeypatch, seconds)
    assert local_anthropic.connections == connections


@pytest.mark.asyncio
async def test_a_connection_that_anthropic_closed_is_replaced(
    local_anthropic, monkeypatch
):
    local_anthropic.closes_after_answer = True
    await ask_twice(monkeypatch, 30)
    assert local_anthropic.connections == local_anthropic.requests == 2


@pytest.mark.asyncio
async def test_the_first_question_uses_the_connection_of_the_warm_up(local_anthropic):
    async with create_client("test-key") as client:
        model = ClaudeLanguageModel("test-model", client)
        await model.warm_up()
        request = LLMRequest(INSTRUCTIONS, QUESTION)
        assert [piece async for piece in model.stream_reply(request)] == ["Paris."]
    assert (local_anthropic.connections, local_anthropic.requests) == (1, 2)


@pytest.mark.asyncio
@pytest.mark.parametrize("first_words", ["", make_start() + make_text("Paris")])
async def test_a_dropped_draft_closes_its_connection(local_anthropic, first_words):
    head = "HTTP/1.1 200 OK\r\nContent-Length: 9999\r\n\r\n" if first_words else ""
    local_anthropic.unfinished_answer = (head + first_words).encode()
    async with create_client("test-key") as client:
        model = ClaudeLanguageModel("test-model", client)
        draft = Draft(model, LLMRequest(INSTRUCTIONS, QUESTION))
        if first_words:
            assert await anext(draft.read()) == "Paris"
        else:
            await wait_until(lambda: local_anthropic.requests == 1)
        assert not local_anthropic.closed_by_client.is_set()

        await draft.drop()
        await wait_until(local_anthropic.closed_by_client.is_set)


@pytest.mark.asyncio
async def test_only_connecting_has_a_shorter_timeout():
    async with create_client("test-key") as client:
        assert client.timeout.connect == 3
        assert client.timeout.read == 10
