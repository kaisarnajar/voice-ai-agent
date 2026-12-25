"""The settings of the app. They come from the .env file."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    # repr=False: never show the keys when the settings are printed.
    deepgram_api_key: str = field(repr=False)
    openrouter_api_key: str = field(repr=False)
    stt_model: str  # speech to text
    llm_model: str  # writes the answers
    tts_model: str  # text to speech
    # How sure we must be that the user has finished talking, from 0 to 1.
    end_of_turn_threshold: float
    use_fake_services: bool  # pretend AI services, see server/fakes.py

    def require_keys(self) -> None:
        """Stop with a clear message if an API key is missing."""
        if self.use_fake_services:
            return  # the fakes need no keys
        if not self.deepgram_api_key:
            raise RuntimeError("Add DEEPGRAM_API_KEY to your .env file.")
        if not self.openrouter_api_key:
            raise RuntimeError("Add OPENROUTER_API_KEY to your .env file.")


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read the settings. Tests can pass their own values in env."""
    if env is None:
        load_dotenv()  # copies the values from .env into os.environ
        env = os.environ

    # "or" uses the default when a value is missing or empty.
    return Settings(
        deepgram_api_key=env.get("DEEPGRAM_API_KEY") or "",
        openrouter_api_key=env.get("OPENROUTER_API_KEY") or "",
        stt_model=env.get("STT_MODEL") or "nova-3",
        llm_model=env.get("LLM_MODEL") or "anthropic/claude-haiku-4.5",
        tts_model=env.get("TTS_MODEL") or "aura-2-thalia-en",
        end_of_turn_threshold=read_number(env, "END_OF_TURN_THRESHOLD", default=0.7),
        use_fake_services=read_true_or_false(env, "USE_FAKE_SERVICES", default=False),
    )


def read_number(env: Mapping[str, str], name: str, default: float) -> float:
    text = env.get(name)
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{name} must be a number, for example {default}") from None


def read_true_or_false(env: Mapping[str, str], name: str, default: bool) -> bool:
    text = env.get(name)
    if not text:
        return default
    if text.lower() == "true":
        return True
    if text.lower() == "false":
        return False
    raise ValueError(f"{name} must be true or false")
