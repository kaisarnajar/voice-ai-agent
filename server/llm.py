import logging
from collections.abc import AsyncIterator

import anthropic

from server.conversation import ClaudeRequest
from server.errors import ServiceError

TIMEOUT = 10.0  # seconds
MAX_TOKENS = 1024  # for the answer and the thinking before it
STOPPED_EARLY = "The AI model stopped in the middle of its answer."

logger = logging.getLogger("uvicorn.error")


class AnswerCutOff(Exception):
    """The answer reached MAX_TOKENS."""


def create_client(api_key: str) -> anthropic.AsyncAnthropic:
    # One retry only: the user is waiting for the answer.
    return anthropic.AsyncAnthropic(api_key=api_key, timeout=TIMEOUT, max_retries=1)


class ClaudeLanguageModel:
    def __init__(self, model: str, client: anthropic.AsyncAnthropic):
        self.model = model
        self.client = client

    async def stream_reply(self, request: ClaudeRequest) -> AsyncIterator[str]:
        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=request.system,
                messages=request.messages,
                output_config={"effort": "low"},  # think little, answer fast
            ) as stream:
                # text_stream skips the model's thinking.
                async for piece in stream.text_stream:
                    yield piece
                message = await stream.get_final_message()
        except anthropic.APIError as error:
            raise explain_error(error) from None

        check_ending(message.stop_reason)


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
