import logging
from collections.abc import AsyncIterator

import anthropic
from anthropic.types import Message

from server.errors import ServiceError
from server.llm import AnswerCutOff, LLMRequest, ToolCall
from server.tools.registry import Tool

TIMEOUT = 10.0  # seconds
MAX_TOKENS = 1024  # for the answer and the thinking before it
STOPPED_EARLY = "The AI model stopped in the middle of its answer."

logger = logging.getLogger("uvicorn.error")


def create_client(api_key: str) -> anthropic.AsyncAnthropic:
    # One retry only: the user is waiting for the answer.
    return anthropic.AsyncAnthropic(api_key=api_key, timeout=TIMEOUT, max_retries=1)


class ClaudeLanguageModel:
    def __init__(self, model: str, client: anthropic.AsyncAnthropic):
        self.model = model
        self.client = client

    async def stream_reply(self, request: LLMRequest) -> AsyncIterator[str | ToolCall]:
        system = [{"type": "text", "text": text} for text in request.instructions]
        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=request.messages,
                tools=[describe_tool(tool) for tool in request.tools],
                output_config={"effort": "low"},  # think little, answer fast
            ) as stream:
                # text_stream skips the model's thinking.
                async for piece in stream.text_stream:
                    yield piece
                message = await stream.get_final_message()
        except anthropic.APIError as error:
            raise explain_error(error) from None
        except ValueError:  # the inputs of the newest tool call are not valid JSON
            for tool_call in find_broken_tool_calls(stream.current_message_snapshot):
                yield tool_call
            return

        check_ending(message.stop_reason)
        for tool_call in find_tool_calls(message):
            yield tool_call


def describe_tool(tool: Tool) -> dict:
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.make_input_schema(),
    }


def find_tool_calls(message: Message) -> list[ToolCall]:
    return [
        ToolCall(block.id, block.name, block.input)
        for block in message.content
        if block.type == "tool_use"
    ]


def find_broken_tool_calls(message: Message) -> list[ToolCall]:
    tool_calls = find_tool_calls(message)
    if not tool_calls:
        raise ServiceError(STOPPED_EARLY)
    tool_calls[-1].inputs = None
    return tool_calls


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
