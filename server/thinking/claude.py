import json
from collections.abc import AsyncGenerator

import anthropic
import httpx2
from anthropic.types import Message

from server.errors import ServiceError
from server.log import logger
from server.records.usage import Usage
from server.thinking.llm import (
    AnswerCutOff,
    LLMRequest,
    ToolCall,
    ToolRequest,
    ToolResult,
    ToolRound,
)
from server.thinking.prompts import SUMMARY_PROMPT
from server.thinking.summary import make_summary_input
from server.tools.registry import Tool

TIMEOUT = 10.0  # seconds
CONNECT_TIMEOUT = 3.0  # seconds
LONGEST_IDLE = 300.0  # seconds without a request; the default is only 5
MAX_TOKENS = 1024  # for the answer and the thinking before it
SUMMARY_TIMEOUT = 15.0  # seconds; nobody waits for it
SUMMARY_MAX_TOKENS = 2048  # a summary uses about 300, but sometimes twice as many
STOPPED_EARLY = "The AI model stopped in the middle of its answer."


def create_client(api_key: str) -> anthropic.AsyncAnthropic:
    limits = httpx2.Limits(keepalive_expiry=LONGEST_IDLE)
    return anthropic.AsyncAnthropic(
        api_key=api_key,
        timeout=httpx2.Timeout(TIMEOUT, connect=CONNECT_TIMEOUT),
        max_retries=1,  # only one: the user is waiting for the answer
        http_client=anthropic.DefaultAsyncHttpxClient(limits=limits),
    )


class ClaudeLanguageModel:
    def __init__(
        self, model: str, client: anthropic.AsyncAnthropic, usage: Usage | None = None
    ):
        self.model = model
        self.client = client
        self.usage = usage or Usage()

    def count_in(self, usage: Usage) -> "ClaudeLanguageModel":
        return ClaudeLanguageModel(self.model, self.client, usage)

    async def stream_reply(
        self, request: LLMRequest
    ) -> AsyncGenerator[str | ToolRequest]:
        system = [{"type": "text", "text": text} for text in request.instructions]
        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=make_messages(request.messages),
                tools=[describe_tool(tool) for tool in request.tools],
                tool_choice={"type": "auto" if request.can_use_tools else "none"},
                output_config={"effort": "low"},  # think little, answer fast
            ) as stream:
                async for event in stream:
                    # Counted at once, because we may close the stream early.
                    if event.type == "message_start":
                        self.usage.input_tokens += event.message.usage.input_tokens
                    elif event.type == "message_delta":
                        self.usage.output_tokens += event.usage.output_tokens
                    elif event.type == "text":
                        yield event.text
                message = await stream.get_final_message()
        except anthropic.APIError as error:
            raise explain_error(error) from None
        except ValueError:  # the inputs of the newest tool call are not valid JSON
            yield make_broken_tool_request(stream.current_message_snapshot)
            return

        check_ending(message.stop_reason)
        tool_request = make_tool_request(message)
        if tool_request.tool_calls:
            yield tool_request

    async def summarize(
        self, messages: list[dict | ToolRound], older_summary: str = ""
    ) -> str:
        client = self.client.with_options(timeout=SUMMARY_TIMEOUT, max_retries=0)
        summary_input = make_summary_input(messages, older_summary)
        try:
            message = await client.messages.create(
                model=self.model,
                max_tokens=SUMMARY_MAX_TOKENS,
                system=SUMMARY_PROMPT,
                messages=[{"role": "user", "content": summary_input}],
                output_config={"effort": "low"},
            )
        except anthropic.APIError as error:
            raise explain_error(error) from None

        self.usage.input_tokens += message.usage.input_tokens
        self.usage.output_tokens += message.usage.output_tokens
        summary = get_text(message)
        if message.stop_reason != "end_turn" or not summary:
            raise ServiceError("The AI model did not finish the summary.")
        return summary

    async def warm_up(self) -> None:
        # This free request leaves an open connection for the first question.
        client = self.client.with_options(max_retries=0)
        try:
            await client.models.retrieve(self.model)
        except anthropic.APIError as error:
            raise explain_error(error) from None


def describe_tool(tool: Tool) -> dict:
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.make_input_schema(),
    }


def make_messages(messages: list[dict | ToolRound]) -> list[dict]:
    claude_messages = []
    for message in messages:
        if isinstance(message, ToolRound):
            claude_messages += make_tool_messages(message)
        else:
            claude_messages.append(message)
    return claude_messages


def make_tool_messages(tool_round: ToolRound) -> list[dict]:
    request = tool_round.request
    results = [make_tool_result(result) for result in tool_round.results]
    return [
        {"role": "assistant", "content": request.original or make_content(request)},
        {"role": "user", "content": results},
    ]


def make_content(request: ToolRequest) -> list[dict]:
    content = []
    if request.text:
        content.append({"type": "text", "text": request.text})
    for call in request.tool_calls:
        content.append(
            {
                "type": "tool_use",
                "id": call.call_id,
                "name": call.tool_name,
                "input": call.inputs or {},
            }
        )
    return content


def make_tool_result(result: ToolResult) -> dict:
    return {
        "type": "tool_result",
        "tool_use_id": result.call_id,
        "content": json.dumps(result.content, ensure_ascii=False),
        "is_error": result.is_error,
    }


def make_tool_request(message: Message) -> ToolRequest:
    texts = [block.text for block in message.content if block.type == "text"]
    tool_calls = [
        ToolCall(block.id, block.name, block.input)
        for block in message.content
        if block.type == "tool_use"
    ]
    return ToolRequest(" ".join(texts), tool_calls, original=message.content)


def get_text(message: Message) -> str:
    texts = [block.text for block in message.content if block.type == "text"]
    return "".join(texts).strip()


def make_broken_tool_request(message: Message) -> ToolRequest:
    tool_request = make_tool_request(message)
    if not tool_request.tool_calls:
        raise ServiceError(STOPPED_EARLY)
    tool_request.tool_calls[-1].inputs = None
    return tool_request


def check_ending(stop_reason: str | None) -> None:
    if stop_reason is None:  # the connection closed too early
        raise ServiceError(STOPPED_EARLY)
    if stop_reason == "refusal":
        raise ServiceError("The AI model did not want to answer this.")
    if stop_reason == "max_tokens":
        raise AnswerCutOff


def explain_error(error: anthropic.APIError) -> ServiceError:
    if isinstance(error, anthropic.AuthenticationError):
        return ServiceError("Anthropic refused the key. Check ANTHROPIC_API_KEY.")
    if isinstance(error, anthropic.APITimeoutError):
        return ServiceError("The AI model took too long.")
    if isinstance(error, anthropic.APIConnectionError):
        return ServiceError("We could not reach Anthropic.")

    logger.warning("Anthropic error: %s", error.message)
    status = getattr(error, "status_code", None)
    if status is None or status == 200:  # the answer had already started
        return ServiceError(STOPPED_EARLY)
    return ServiceError(f"The AI model failed (error {status}).")
