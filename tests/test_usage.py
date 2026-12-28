import asyncio

import anthropic
import httpx2
import pytest
from test_barge_in import say, say_everything
from test_calls import read_calls
from test_claude import make_end, make_start, make_text, stream
from test_idle import (  # noqa: F401
    CHECK_IN,
    call,
    conversation,
    finish_reply,
    get_sentences,
    wait_long,
)
from test_summary import make_reply
from test_web import TEXT, make_message

from server.audio import FRAME_BYTES
from server.hearing.flux import TurnChange
from server.records.usage import Usage
from server.thinking.claude import ClaudeLanguageModel
from server.thinking.claude_web import ClaudeWeb
from server.thinking.llm import LLMRequest

SILENT_FRAME = bytes(FRAME_BYTES)
REQUEST = LLMRequest(["Be friendly."], [{"role": "user", "content": "Hello."}])


async def count(service_class, reply, action):
    """What one action with a pretend Anthropic adds to the usage of a call."""
    transport = httpx2.MockTransport(lambda request: reply)
    async with anthropic.AsyncAnthropic(
        api_key="test-key",
        http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
    ) as client:
        shared_service = service_class("test-model", client)
        usage = Usage()
        await action(shared_service.count_in(usage))
        assert shared_service.usage == Usage()
    return usage


@pytest.mark.asyncio
async def test_an_answer_adds_its_tokens():
    async def read_answer(model):
        assert [piece async for piece in model.stream_reply(REQUEST)] == ["Paris."]

    reply = stream(make_start(), make_text("Paris."), make_end())
    usage = await count(ClaudeLanguageModel, reply, read_answer)
    assert usage == Usage(input_tokens=1, output_tokens=1)


@pytest.mark.asyncio
async def test_an_answer_that_we_stop_early_still_costs_its_input():
    async def stop_early(model):
        pieces = model.stream_reply(REQUEST)
        await anext(pieces)
        await pieces.aclose()

    reply = stream(make_start(), make_text("Paris.", "Really."), make_end())
    usage = await count(ClaudeLanguageModel, reply, stop_early)
    assert usage == Usage(input_tokens=1)


@pytest.mark.asyncio
async def test_a_failed_summary_adds_its_tokens_too():
    async def summarize(model):
        with pytest.raises(Exception, match="did not finish"):
            await model.summarize(REQUEST.messages)

    reply = make_reply("Order 56", stop_reason="max_tokens")
    usage = await count(ClaudeLanguageModel, reply, summarize)
    assert usage.input_tokens > 0 and usage.output_tokens > 0


@pytest.mark.asyncio
async def test_a_web_search_is_counted():
    message = make_message(TEXT)
    message["usage"]["server_tool_use"] = {
        "web_search_requests": 2,
        "web_fetch_requests": 0,
    }
    reply = httpx2.Response(200, json=message)
    usage = await count(ClaudeWeb, reply, lambda web: web.search("Who won?"))
    assert usage == Usage(input_tokens=1, output_tokens=1, web_searches=2)


@pytest.mark.asyncio
async def test_the_totals_match_a_scripted_call(call, browser, reply_with):  # noqa: F811
    reply_with(["Never heard."], ["It is noon."])
    for _ in range(100):  # 2 seconds
        call.add_audio(SILENT_FRAME)
    await say(call, "What time", TurnChange.STARTED)
    await say(call, "What time", TurnChange.PROBABLY_ENDED)
    await asyncio.sleep(0.01)
    await say(call, "What time is it?", TurnChange.RESUMED)
    await say(call, "What time is it?", TurnChange.ENDED)
    await finish_reply(call, browser)
    await wait_long()  # the check-in is a stored clip
    assert get_sentences(browser) == [CHECK_IN]

    [saved_call] = await read_calls(call)
    assert saved_call["usage"] == {
        "sent_audio_seconds": 2.0,
        "input_tokens": 0,  # the stand-in has no tokens
        "output_tokens": 0,
        "web_searches": 0,
        "spoken_characters": len("It is noon."),
        "wasted_drafts": 1,
    }


@pytest.mark.asyncio
async def test_each_start_counts_from_zero(call, browser):  # noqa: F811
    call.add_audio(SILENT_FRAME)
    await say_everything(call, "Hello.")
    await finish_reply(call, browser)
    await call.stop(heard_seconds=0)
    call.add_audio(SILENT_FRAME)  # nobody listens now
    call.start()
    first, second = await read_calls(call)
    assert first["usage"]["spoken_characters"] > 0
    assert not any(second["usage"].values())


def test_two_calls_do_not_share_their_usage(services):
    first, second = services.for_one_call(), services.for_one_call()
    first.usage.spoken_characters += 5
    assert second.usage == Usage()
    assert first.speech_to_text is second.speech_to_text
