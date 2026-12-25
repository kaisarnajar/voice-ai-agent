"""Settings, read from environment variables and the .env file."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    # repr=False keeps the keys out of logs and error messages.
    deepgram_api_key: str = field(default="", repr=False)
    openrouter_api_key: str = field(default="", repr=False)
    stt_model: str = "nova-3"
    llm_model: str = "anthropic/claude-haiku-4.5"
    tts_model: str = "aura-2-thalia-en"
    eot_threshold: float = 0.7  # how sure we must be that the user is done

    def require_keys(self) -> None:
        """Raise a clear error if an API key is missing."""
        keys = ("deepgram_api_key", "openrouter_api_key")
        missing = [name.upper() for name in keys if not getattr(self, name)]
        if missing:
            raise RuntimeError(
                f"Missing {', '.join(missing)}. Add it to your .env file."
            )


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from env. Empty or missing values use the defaults."""
    if env is None:
        load_dotenv()
        env = os.environ
    names = Settings.__dataclass_fields__
    values = {name: env[name.upper()] for name in names if env.get(name.upper())}
    if "eot_threshold" in values:
        try:
            values["eot_threshold"] = float(values["eot_threshold"])
        except ValueError:
            raise ValueError(
                "EOT_THRESHOLD must be a number, for example 0.7"
            ) from None
    return Settings(**values)
