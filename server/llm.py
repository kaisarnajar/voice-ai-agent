"""The language model that writes the agent's answers: Claude, by Anthropic."""

import logging
from collections.abc import AsyncIterator

import anthropic

from server.errors import ServiceError
from server.prompts import VOICE_PROMPT

TIMEOUT = 10.0  # seconds without any answer before we give up
MAX_TOKENS = 1024  # plenty for a short answer and the thinking before it
STOPPED_EARLY = "The AI model stopped in the middle of its answer."

logger = logging.getLogger("uvicorn.error")


def create_client(api_key: str) -> anthropic.AsyncAnthropic:
    # One retry only: the user is waiting for the answer.
    return anthropic.AsyncAnthropic(api_key=api_key, timeout=TIMEOUT, max_retries=1)


class ClaudeLanguageModel:
    def __init__(self, model: str, client: anthropic.AsyncAnthropic):
        self.model = model
        self.client = client  # tests pass one that never uses the internet

    async def reply(self, messages: list[dict]) -> str:
        """Write the whole answer to the conversation so far."""
        pieces = [piece async for piece in self.stream_reply(messages)]
        return "".join(pieces).strip()

    async def stream_reply(self, messages: list[dict]) -> AsyncIterator[str]:
        """Write the answer, and hand over each piece of text when it arrives."""
        has_text = False
        try:
            async with self.client.messages.stream(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=VOICE_PROMPT,
                messages=messages,
                output_config={"effort": "low"},  # think little, answer fast
            ) as stream:
                # text_stream skips the model's thinking.
                async for piece in stream.text_stream:
                    if piece.strip():
                        has_text = True
                    yield piece
                message = await stream.get_final_message()
        except anthropic.APIError as error:
            raise explain_error(error) from None

        check_ending(message.stop_reason, has_text)


def check_ending(stop_reason: str | None, has_text: bool) -> None:
    """Did the answer end in a normal way?"""
    if stop_reason is None:  # the connection closed too early
        raise ServiceError(STOPPED_EARLY)
    if stop_reason == "refusal":
        raise ServiceError("The AI model did not want to answer this.")
    if not has_text:
        raise ServiceError("The AI model gave an empty answer.")


def explain_error(error: anthropic.APIError) -> ServiceError:
    """Turn Anthropic's error into clear words for the user."""
    if isinstance(error, anthropic.AuthenticationError):
        return ServiceError("Anthropic refused the key. Check ANTHROPIC_API_KEY.")
    if isinstance(error, anthropic.APITimeoutError):
        return ServiceError("The AI model took too long.")
    if isinstance(error, anthropic.APIConnectionError):
        return ServiceError("We could not reach Anthropic.")

    # For example, no credit left. The details are only for our terminal.
    logger.warning("Anthropic error: %s", error.message)
    status = getattr(error, "status_code", None)
    if status is None or status == 200:  # the answer had already started
        return ServiceError(STOPPED_EARLY)
    return ServiceError(f"The AI model failed (error {status}).")
