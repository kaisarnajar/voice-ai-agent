"""The language model that writes the agent's answers: Claude, by Anthropic."""

import logging

import anthropic
from anthropic.types import Message

from server.errors import ServiceError
from server.prompts import VOICE_PROMPT

TIMEOUT = 10.0  # seconds without any answer before we give up
MAX_TOKENS = 1024  # plenty for a short answer and the thinking before it

logger = logging.getLogger("uvicorn.error")


def create_client(api_key: str) -> anthropic.AsyncAnthropic:
    # One retry only: the user is waiting for the answer.
    return anthropic.AsyncAnthropic(api_key=api_key, timeout=TIMEOUT, max_retries=1)


class ClaudeLanguageModel:
    def __init__(self, model: str, client: anthropic.AsyncAnthropic):
        self.model = model
        self.client = client  # tests pass one that never uses the internet

    async def reply(self, messages: list[dict]) -> str:
        """Write the agent's answer to the conversation so far."""
        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                system=VOICE_PROMPT,
                messages=messages,
                output_config={"effort": "low"},  # think little, answer fast
            )
        except anthropic.AuthenticationError:
            raise ServiceError(
                "Anthropic refused the key. Check ANTHROPIC_API_KEY."
            ) from None
        except anthropic.APIStatusError as error:
            # For example, no credit left. The details are only for our terminal.
            logger.warning("Anthropic error: %s", error.message)
            raise ServiceError(
                f"The AI model failed (error {error.status_code})."
            ) from None
        except anthropic.APITimeoutError:
            raise ServiceError("The AI model took too long.") from None
        except anthropic.APIConnectionError:
            raise ServiceError("We could not reach Anthropic.") from None

        return read_answer(response)


def read_answer(response: Message) -> str:
    """Join the text parts. The model's thinking comes in other parts."""
    if response.stop_reason == "refusal":
        raise ServiceError("The AI model did not want to answer this.")

    texts = [part.text for part in response.content if part.type == "text"]
    answer = "".join(texts).strip()
    if not answer:
        raise ServiceError("The AI model gave an empty answer.")
    return answer
