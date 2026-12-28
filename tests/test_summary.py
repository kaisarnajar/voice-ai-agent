import json

import anthropic
import httpx2
import pytest

from server.errors import ServiceError
from server.thinking.claude import ClaudeLanguageModel
from server.thinking.llm import ToolCall, ToolRequest, ToolResult, ToolRound
from server.thinking.summary import MOST_LETTERS, make_summary_input

QUESTION = {"role": "user", "content": "Cancel order 5678."}
ANSWER = {"role": "assistant", "content": "Shall I cancel it?"}


def make_round(content, inputs=None, is_error=False, text=""):
    call = ToolCall("call_1", "cancel_order", inputs or {"order_id": "5678"})
    result = ToolResult("call_1", content, is_error)
    return ToolRound(ToolRequest(text, [call]), [result])


def read_conversation(*messages):
    return json.loads(make_summary_input(list(messages), ""))["conversation"]


async def summarize(pretend_anthropic, messages=(QUESTION, ANSWER), older_summary=""):
    transport = httpx2.MockTransport(pretend_anthropic)
    async with anthropic.AsyncAnthropic(
        api_key="test-key",
        http_client=anthropic.DefaultAsyncHttpxClient(transport=transport),
    ) as client:
        model = ClaudeLanguageModel("test-model", client)
        return await model.summarize(list(messages), older_summary)


def make_reply(*texts, stop_reason="end_turn"):
    message = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": [{"type": "text", "text": text} for text in texts],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    return httpx2.Response(200, json=message)


def test_the_words_of_both_sides_are_in_the_input():
    assert read_conversation(QUESTION, ANSWER) == [
        {"user": "Cancel order 5678."},
        {"agent": "Shall I cancel it?"},
    ]


def test_a_tool_is_in_the_input_with_its_inputs_and_its_result():
    result = {"status": "Not done yet. We ask the user first."}
    assert read_conversation(make_round(result, text="One moment.")) == [
        {"agent": "One moment."},
        {"tool": "cancel_order", "inputs": {"order_id": "5678"}, "result": result},
    ]


def test_an_error_is_in_the_input():
    lines = read_conversation(make_round({"error": "No such order."}, is_error=True))
    assert lines[0]["result"] == {"error": "No such order."}


def test_each_result_belongs_to_its_own_call():
    calls = [ToolCall("a", "get_time", {}), ToolCall("b", "get_weather", None)]
    results = [ToolResult("b", {"sky": "clear"}), ToolResult("a", {"time": "9 AM"})]
    lines = read_conversation(ToolRound(ToolRequest("", calls), results))
    assert [line["result"] for line in lines] == [{"time": "9 AM"}, {"sky": "clear"}]


def test_long_inputs_and_results_are_shortened():
    long_content = {"text": "a" * 10_000}
    line = read_conversation(make_round(long_content, inputs=long_content))[0]
    for text in (line["inputs"], line["result"]):
        assert text.endswith("[the rest is left out]")
        assert len(text) < MOST_LETTERS + 50


@pytest.mark.asyncio
async def test_a_summary_is_a_plain_request_without_tools():
    requests = []

    def pretend_anthropic(request):
        requests.append(json.loads(request.content))
        return make_reply(" Order 5678 was ", "not cancelled. ")

    summary = await summarize(pretend_anthropic, older_summary="The user is Meera.")
    assert summary == "Order 5678 was not cancelled."

    body = requests[0]
    assert "tools" not in body
    assert "Summarize it" in body["system"]
    assert len(body["messages"]) == 1
    summary_input = json.loads(body["messages"][0]["content"])
    assert summary_input["older_summary"] == "The user is Meera."
    assert summary_input["conversation"][0] == {"user": "Cancel order 5678."}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "reply",
    [
        make_reply("Order 56", stop_reason="max_tokens"),
        make_reply("I can not.", stop_reason="refusal"),
        make_reply(" "),
        make_reply(),
    ],
)
async def test_a_summary_that_is_cut_off_or_empty_is_a_failure(reply):
    with pytest.raises(ServiceError, match="did not finish"):
        await summarize(lambda request: reply)


@pytest.mark.asyncio
async def test_a_failed_summary_is_not_tried_again():
    requests = []

    def pretend_anthropic(request):
        requests.append(request)
        raise httpx2.ReadTimeout("too slow")

    with pytest.raises(ServiceError, match="too long"):
        await summarize(pretend_anthropic)
    assert len(requests) == 1
