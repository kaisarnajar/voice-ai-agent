import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    # repr=False: never show the keys when the settings are printed.
    deepgram_api_key: str = field(repr=False)
    anthropic_api_key: str = field(repr=False)
    stt_model: str
    flux_model: str
    llm_model: str
    tts_model: str
    end_of_turn_threshold: float

    def require_keys(self) -> None:
        if not self.deepgram_api_key:
            raise RuntimeError("Add DEEPGRAM_API_KEY to your .env file.")
        if not self.anthropic_api_key:
            raise RuntimeError("Add ANTHROPIC_API_KEY to your .env file.")


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    if env is None:
        load_dotenv()
        env = os.environ

    # "or" uses the default when a value is missing or empty.
    return Settings(
        deepgram_api_key=env.get("DEEPGRAM_API_KEY") or "",
        anthropic_api_key=env.get("ANTHROPIC_API_KEY") or "",
        stt_model=env.get("STT_MODEL") or "nova-3",
        flux_model=env.get("FLUX_MODEL") or "flux-general-en-v1.5",
        llm_model=env.get("LLM_MODEL") or "claude-haiku-5-5",
        tts_model=env.get("TTS_MODEL") or "aura-2-thalia-en",
        end_of_turn_threshold=read_number(env, "END_OF_TURN_THRESHOLD", default=0.7),
    )


def read_number(env: Mapping[str, str], name: str, default: float) -> float:
    text = env.get(name)
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{name} must be a number, for example {default}") from None
