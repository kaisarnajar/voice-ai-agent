import json

import anthropic
import httpx2
import pytest

from server.thinking.claude_web import ClaudeWeb
from server.tools.registry import ToolError
from server.tools.web import WebVisitor, is_home_page

TEXT = {"type": "text", "text": "Spain won."}
FOUND = {
    "type": "web_search_tool_result",
    "tool_use_id": "srvtoolu_1",
    "content": [
        {
            "type": "web_search_result",
            "title": "BBC Sport",
            "url": "https://bbc.com/sport",
            "encrypted_content": "abc",
            "page_age": None,
        }
    ],
}
FAILED = {
    "type": "web_search_tool_result",
    "tool_use_id": "srvtoolu_1",
    "content": {"type": "web_search_tool_result_error", "error_code": "unavailable"},
}


def make_message(*content, stop_reason="end_turn"):
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": list(content),
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


async def use_web(action, message, status=200):
    requests = []

    def pretend_anthropic(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(status, json=message)

    transport = httpx2.MockTransport(pretend_anthropic)
    async with anthropic.AsyncAnthropic(
        api_key="test-key",
        max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
    ) as client:
        result = await action(ClaudeWeb("test-model", client))
    return requests[0], result


@pytest.mark.asyncio
async def test_a_search_returns_the_answer_and_its_sources():
    request, result = await use_web(
        lambda web: web.search("Who won?"), make_message(FOUND, TEXT)
    )
    assert request["tools"][0]["name"] == "web_search"
    assert "Who won?" in request["messages"][0]["content"]
    source = {"title": "BBC Sport", "url": "https://bbc.com/sport"}
    assert result == {"answer": "Spain won.", "sources": [source]}


@pytest.mark.asyncio
async def test_a_page_is_read():
    request, result = await use_web(
        lambda web: web.read_page("https://bbc.com", "Who won?"), make_message(TEXT)
    )
    assert request["tools"][0]["name"] == "web_fetch"
    assert "https://bbc.com" in request["messages"][0]["content"]
    assert result == {"answer": "Spain won.", "url": "https://bbc.com"}


@pytest.mark.asyncio
async def test_a_failed_search_still_gives_the_words_of_the_model():
    sorry = {"type": "text", "text": "I found nothing."}
    _, result = await use_web(lambda web: web.search("?"), make_message(FAILED, sorry))
    assert result == {"answer": "I found nothing.", "sources": []}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "status"),
    [
        (make_message(FOUND), 200),
        (make_message(TEXT, stop_reason="pause_turn"), 200),
        ({"type": "error", "error": {"type": "api_error", "message": "x"}}, 500),
    ],
)
async def test_without_an_answer_the_tool_fails(message, status):
    with pytest.raises(ToolError):
        await use_web(lambda web: web.search("Who won?"), message, status)


@pytest.mark.asyncio
async def test_only_found_pages_and_home_pages_are_read(services):
    visitor = WebVisitor(services.web)
    url = "https://tea.example/news"
    with pytest.raises(ToolError, match="Search first"):
        await visitor.read_page(url, "What is new?")
    await visitor.search("Tea news")
    assert (await visitor.read_page(url, "What is new?"))["url"] == url
    assert await visitor.read_page("https://bbc.com/", "What is new?")


@pytest.mark.parametrize(
    "url",
    ["", "bbc.com", "http://bbc.com", "https://bad.com/secret", "https://bad.com?s=1"]
    + ["https://bbc.com@bad.com", "https://bad.com#secret", "https://[bad"],
)
def test_an_address_that_could_carry_secrets_is_no_home_page(url):
    assert not is_home_page(url)
