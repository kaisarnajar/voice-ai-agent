from dataclasses import dataclass

from server.speaking.canned import LINES
from server.speaking.fillers import LOOKUP_LINES, PROGRESS_LINES, WAITING_LINES
from server.thinking.prompts import VOICE_PROMPT

APOLOGY = "Sorry, I don't have an answer to that. Could you ask it another way?"


@dataclass(frozen=True)
class Agent:
    """What makes one agent different from another one."""

    prompt: str
    voice: str  # a Deepgram model, and TTS_MODEL in .env replaces it
    tool_names: tuple[str, ...] | None  # None: every tool that we have
    lines: dict[str, str]  # with the same names as LINES
    lookup_lines: tuple[str, ...]
    waiting_lines: tuple[str, ...]
    progress_lines: tuple[str, ...]
    apology: str


# The server uses this one.
AGENT = Agent(
    prompt=VOICE_PROMPT,
    voice="aura-2-thalia-en",
    tool_names=None,
    lines=LINES,
    lookup_lines=LOOKUP_LINES,
    waiting_lines=WAITING_LINES,
    progress_lines=PROGRESS_LINES,
    apology=APOLOGY,
)
