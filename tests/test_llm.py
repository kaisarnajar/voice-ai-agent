"""Tests for the language model. A pretend Anthropic answers, so no key is needed."""

import json

import anthropic
import httpx2
import pytest

from server.errors import ServiceError
from server.llm import ClaudeLanguageModel
from server.prompts import VOICE_PROMPT

QUESTION = [{"role": "user", "content": "What is the capital of France?"}]


async def ask(pretend_anthropic, messages=QUESTION):
    """Run reply(). The function we pass in plays the part of Anthropic."""
    transport = httpx2.MockTransport(pretend_anthropic)
    async with anthropic.AsyncAnthropic(
        api_key="test-key",
        max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
    ) as client:
        return await ClaudeLanguageModel("test-model", client).reply(messages)


def answer_with(content, stop_reason="end_turn"):
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "test-model",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    )


@pytest.mark.asyncio
async def test_the_prompt_and_the_conversation_are_sent():
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        return answer_with([{"type": "text", "text": "Paris."}])

    conversation = [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello!"},
        *QUESTION,
    ]
    assert await ask(pretend_anthropic, conversation) == "Paris."

    request = requests[0]
    body = json.loads(request.content)
    assert request.headers["Authorization"] == "Bearer test-key"
    assert body["model"] == "test-model"
    assert body["system"] == VOICE_PROMPT
    assert body["messages"] == conversation


@pytest.mark.asyncio
async def test_thinking_is_not_part_of_the_answer():
    content = [
        {"type": "thinking", "thinking": "Easy.", "signature": "x"},
        {"type": "text", "text": "Paris."},
    ]
    assert await ask(lambda request: answer_with(content)) == "Paris."


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx2.Response(401), "Check ANTHROPIC_API_KEY"),
        (httpx2.Response(400), "error 400"),
        (httpx2.Response(529), "error 529"),
        (answer_with([]), "empty answer"),
        (answer_with([], stop_reason="refusal"), "did not want to answer"),
    ],
)
async def test_a_bad_answer_is_explained(response, error):
    with pytest.raises(ServiceError, match=error):
        await ask(lambda request: response)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("problem", "error"),
    [
        (httpx2.ReadTimeout("too slow"), "took too long"),
        (httpx2.ConnectError("no internet"), "could not reach"),
    ],
)
async def test_a_failed_connection_is_explained(problem, error):
    def pretend_anthropic(request):
        raise problem

    with pytest.raises(ServiceError, match=error):
        await ask(pretend_anthropic)
