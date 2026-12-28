import asyncio
import json

import anthropic
import httpx2
import pytest

from server.errors import ServiceError
from server.thinking.claude import ClaudeLanguageModel
from server.thinking.llm import (
    AnswerCutOff,
    LLMRequest,
    ToolCall,
    ToolRequest,
    ToolResult,
    ToolRound,
)
from server.tools.registry import Tool

INSTRUCTIONS = ["Be friendly.", "Today is Monday."]
QUESTION = [{"role": "user", "content": "What is the capital of France?"}]


async def ask(pretend_anthropic, messages=QUESTION, tools=(), can_use_tools=True):
    transport = httpx2.MockTransport(pretend_anthropic)
    async with anthropic.AsyncAnthropic(
        api_key="test-key",
        max_retries=0,
        http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
    ) as client:
        model = ClaudeLanguageModel("test-model", client)
        request = LLMRequest(INSTRUCTIONS, messages, list(tools), can_use_tools)
        return [piece async for piece in model.stream_reply(request)]


def make_event(event):
    return f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"


def make_start():
    message = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    return make_event({"type": "message_start", "message": message})


def make_block(index, block, deltas):
    start = {"type": "content_block_start", "index": index, "content_block": block}
    events = [start]
    for delta in deltas:
        events.append({"type": "content_block_delta", "index": index, "delta": delta})
    events.append({"type": "content_block_stop", "index": index})
    return "".join(make_event(event) for event in events)


def make_text(*pieces, index=0):
    deltas = [{"type": "text_delta", "text": piece} for piece in pieces]
    return make_block(index, {"type": "text", "text": ""}, deltas)


def make_tool_call(call_id, name, *parts, index=0):
    block = {"type": "tool_use", "id": call_id, "name": name, "input": {}}
    deltas = [{"type": "input_json_delta", "partial_json": part} for part in parts]
    return make_block(index, block, deltas)


def make_end(stop_reason="end_turn"):
    delta = {"stop_reason": stop_reason, "stop_sequence": None}
    end = {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 1}}
    return make_event(end) + make_event({"type": "message_stop"})


def make_overloaded_error():
    error = {"type": "overloaded_error", "message": "Overloaded"}
    return make_event({"type": "error", "error": error})


def stream(*parts):
    return httpx2.Response(
        200, headers={"content-type": "text/event-stream"}, text="".join(parts)
    )


@pytest.mark.asyncio
async def test_the_prompt_and_the_conversation_are_sent():
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        return stream(make_start(), make_text("Paris."), make_end())

    conversation = [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello!"},
        *QUESTION,
    ]
    assert await ask(pretend_anthropic, conversation) == ["Paris."]

    request = requests[0]
    body = json.loads(request.content)
    assert request.headers["Authorization"] == "Bearer test-key"
    assert body["model"] == "test-model"
    assert body["system"] == [
        {"type": "text", "text": "Be friendly."},
        {"type": "text", "text": "Today is Monday."},
    ]
    assert body["messages"] == conversation


@pytest.mark.asyncio
async def test_a_failed_warm_up_is_free_and_not_repeated():
    requests = []

    def pretend_anthropic(request):
        requests.append((request.method, request.url.path))
        return httpx2.Response(500)

    transport = httpx2.MockTransport(pretend_anthropic)
    http_client = anthropic.DefaultAsyncHttpxClient(transport=transport)
    async with anthropic.AsyncAnthropic(
        api_key="test-key", http_client=http_client
    ) as client:
        with pytest.raises(ServiceError):
            await ClaudeLanguageModel("test-model", client).warm_up()
    assert requests == [("GET", "/v1/models/test-model")]


@pytest.mark.asyncio
async def test_the_tools_are_sent_in_the_format_of_claude():
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        return stream(make_start(), make_text("Paris."), make_end())

    async def find_order(order_id):
        return {}

    order_id = {"type": "string", "description": "Four digits"}
    tool = Tool("find_order", "Find an order.", {"order_id": order_id}, find_order)
    await ask(pretend_anthropic, tools=[tool])

    assert json.loads(requests[0].content)["tools"] == [
        {
            "name": "find_order",
            "description": "Find an order.",
            "input_schema": {
                "type": "object",
                "properties": {"order_id": order_id},
                "required": ["order_id"],
                "additionalProperties": False,
            },
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("can_use_tools", "tool_choice"), [(True, "auto"), (False, "none")]
)
async def test_tools_can_be_switched_off(can_use_tools, tool_choice):
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        return stream(make_start(), make_text("Paris."), make_end())

    await ask(pretend_anthropic, can_use_tools=can_use_tools)
    assert json.loads(requests[0].content)["tool_choice"] == {"type": tool_choice}


@pytest.mark.asyncio
async def test_the_pieces_arrive_without_the_thinking():
    thinking = make_block(
        0,
        {"type": "thinking", "thinking": "", "signature": ""},
        [{"type": "thinking_delta", "thinking": "Easy."}],
    )
    text = make_text("The capital", " is", " Paris.", index=1)
    recorded = stream(make_start(), thinking, text, make_end())

    assert await ask(lambda request: recorded) == ["The capital", " is", " Paris."]


@pytest.mark.asyncio
async def test_the_first_piece_does_not_wait_for_the_last():
    finish = asyncio.Event()

    class SlowAnswer(httpx2.AsyncByteStream):
        async def __aiter__(self):
            yield (make_start() + make_text("Hello.")).encode()
            await finish.wait()
            yield make_end().encode()

    def pretend_anthropic(request):
        headers = {"content-type": "text/event-stream"}
        return httpx2.Response(200, headers=headers, stream=SlowAnswer())

    transport = httpx2.MockTransport(pretend_anthropic)
    http_client = anthropic.DefaultAsyncHttpxClient(transport=transport)
    async with anthropic.AsyncAnthropic(api_key="x", http_client=http_client) as client:
        model = ClaudeLanguageModel("test-model", client)
        pieces = model.stream_reply(LLMRequest(INSTRUCTIONS, QUESTION))
        first = await asyncio.wait_for(anext(pieces), timeout=1)
        assert first == "Hello."  # the answer is not finished yet
        finish.set()
        assert [piece async for piece in pieces] == []


@pytest.mark.asyncio
async def test_an_empty_answer_is_not_an_error():
    assert await ask(lambda request: stream(make_start(), make_end())) == []


@pytest.mark.asyncio
async def test_an_answer_that_is_too_long_is_reported():
    recorded = stream(make_start(), make_text("One. Tw"), make_end("max_tokens"))
    with pytest.raises(AnswerCutOff):
        await ask(lambda request: recorded)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx2.Response(401), "Check ANTHROPIC_API_KEY"),
        (httpx2.Response(400), "error 400"),
        (httpx2.Response(529), "error 529"),
        (stream(make_start(), make_end("refusal")), "did not want to answer"),
        (stream(make_start(), make_text("Par")), "in the middle"),
        (
            stream(make_start(), make_text("Par"), make_overloaded_error()),
            "in the middle",
        ),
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("parts", "inputs"),
    [
        (['{"order', '_id": "12', '34"}'], {"order_id": "1234"}),
        ([], {}),
        (['{"order_id": oops}'], None),
    ],
)
async def test_the_inputs_of_a_tool_call_are_joined(parts, inputs):
    tool_call = make_tool_call("call_1", "find_order", *parts)
    recorded = stream(make_start(), tool_call, make_end("tool_use"))
    [tool_request] = await ask(lambda request: recorded)
    assert tool_request.tool_calls == [ToolCall("call_1", "find_order", inputs)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("second_input", "inputs"),
    [('{"city": "Delhi"}', {"city": "Delhi"}), ('{"city": oops}', None)],
)
async def test_the_text_comes_before_all_tool_calls(second_input, inputs):
    recorded = stream(
        make_start(),
        make_text("Let me check."),
        make_tool_call("call_1", "get_weather", '{"city": "Pune"}', index=1),
        make_tool_call("call_2", "get_weather", second_input, index=2),
        make_end("tool_use"),
    )
    text, tool_request = await ask(lambda request: recorded)
    assert text == tool_request.text == "Let me check."
    assert tool_request.tool_calls == [
        ToolCall("call_1", "get_weather", {"city": "Pune"}),
        ToolCall("call_2", "get_weather", inputs),
    ]


async def read_sent_messages(messages):
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        return stream(make_start(), make_text("Sunny."), make_end())

    await ask(pretend_anthropic, messages)
    return json.loads(requests[0].content)["messages"]


@pytest.mark.asyncio
async def test_the_message_of_claude_goes_back_unchanged():
    thinking = make_block(
        0,
        {"type": "thinking", "thinking": "", "signature": ""},
        [{"type": "signature_delta", "signature": "secret"}],
    )
    tool_call = make_tool_call("call_1", "get_weather", '{"city": "Pune"}', index=2)
    text = make_text("Let me check.", index=1)
    recorded = stream(make_start(), thinking, text, tool_call, make_end("tool_use"))
    tool_request = (await ask(lambda request: recorded))[-1]

    tool_round = ToolRound(tool_request, [ToolResult("call_1", {"sky": "clear"})])
    question, answer, results = await read_sent_messages([*QUESTION, tool_round])
    assert question == QUESTION[0]
    assert answer["role"] == "assistant"
    assert answer["content"] == [
        {"type": "thinking", "thinking": "", "signature": "secret"},
        {"type": "text", "text": "Let me check."},
        {
            "type": "tool_use",
            "id": "call_1",
            "name": "get_weather",
            "input": {"city": "Pune"},
        },
    ]
    assert results == {
        "role": "user",
        "content": [
            {
                "type": "tool_result",
                "tool_use_id": "call_1",
                "content": '{"sky": "clear"}',
                "is_error": False,
            }
        ],
    }


@pytest.mark.asyncio
async def test_a_remembered_tool_round_is_built_again():
    calls = [ToolCall("call_1", "find_order", None)]
    problem = ToolResult("call_1", {"error": "Not found"}, is_error=True)
    tool_round = ToolRound(ToolRequest("", calls), [problem])
    _, answer, results = await read_sent_messages([*QUESTION, tool_round])
    assert answer["content"] == [
        {"type": "tool_use", "id": "call_1", "name": "find_order", "input": {}}
    ]
    assert results["content"][0]["is_error"]


@pytest.mark.asyncio
async def test_a_tool_call_that_was_cut_off_is_not_used():
    tool_call = make_tool_call("call_1", "find_order", '{"order_id": "12')
    recorded = stream(make_start(), tool_call, make_end("max_tokens"))
    with pytest.raises(AnswerCutOff):
        await ask(lambda request: recorded)
