import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

from server.deepgram import DEFAULT_HOST

DEFAULT_PAGES = ["http://localhost:3000", "http://127.0.0.1:3000"]
DEFAULT_COMMANDS = [
    "git status",
    "git log -5 --oneline",
    "git diff --stat",
    "df -h",
    "uptime",
]


@dataclass(frozen=True)
class Settings:
    deepgram_api_key: str = field(repr=False)  # never printed with the settings
    anthropic_api_key: str = field(repr=False)
    flux_model: str
    llm_model: str
    tts_model: str  # empty: the voice of the agent
    tts_host: str
    date_order: str  # "dmy" or "mdy"
    end_of_turn_threshold: float
    eager_end_of_turn_threshold: float | None  # None: no drafts
    key_terms: list[str]
    allowed_pages: list[str]
    has_local_tools: bool
    workspace_folder: Path
    allowed_commands: list[str]
    max_calls: int  # at the same time
    max_dollars_per_day: float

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
        flux_model=env.get("FLUX_MODEL") or "flux-general-en-v1.5",
        llm_model=env.get("LLM_MODEL") or "claude-haiku-5-5",
        tts_model=env.get("TTS_MODEL") or "",
        tts_host=env.get("TTS_HOST") or DEFAULT_HOST,
        date_order=read_date_order(env),
        end_of_turn_threshold=read_number(env, "END_OF_TURN_THRESHOLD", default=0.7),
        eager_end_of_turn_threshold=read_eager_threshold(env),
        key_terms=read_list(env, "KEY_TERMS"),
        allowed_pages=read_list(env, "ALLOWED_PAGES") or DEFAULT_PAGES,
        has_local_tools=env.get("LOCAL_TOOLS") == "on",
        allowed_commands=read_list(env, "ALLOWED_COMMANDS") or DEFAULT_COMMANDS,
        workspace_folder=Path(env.get("WORKSPACE_FOLDER") or "workspace").expanduser(),
        max_calls=int(read_limit(env, "MAX_CALLS", default=3, smallest=1)),
        max_dollars_per_day=read_limit(
            env, "MAX_DOLLARS_PER_DAY", default=3, smallest=0.01
        ),
    )


def read_date_order(env: Mapping[str, str]) -> str:
    date_order = env.get("DATE_ORDER") or "dmy"
    if date_order not in ("dmy", "mdy"):
        raise ValueError("DATE_ORDER must be dmy or mdy")
    return date_order


def read_eager_threshold(env: Mapping[str, str]) -> float | None:
    name = "EAGER_END_OF_TURN_THRESHOLD"
    return None if env.get(name) == "off" else read_number(env, name, default=0.4)


def read_number(env: Mapping[str, str], name: str, default: float) -> float:
    text = env.get(name)
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{name} must be a number, for example {default}") from None


def read_limit(
    env: Mapping[str, str], name: str, default: float, smallest: float
) -> float:
    limit = read_number(env, name, default)
    if not smallest <= limit < math.inf:
        raise ValueError(f"{name} must be at least {smallest}")
    return limit


def read_list(env: Mapping[str, str], name: str) -> list[str]:
    text = env.get(name) or ""
    items = [item.strip() for item in text.split(",")]
    return [item for item in items if item]
