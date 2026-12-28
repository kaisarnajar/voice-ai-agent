import re

# Only names that the voice says wrong, with a spelling that it says right.
SPOKEN_NAMES = {
    ".env": "dot E N V",
    "asyncio": "async I O",
    "chmod": "C H mod",
    "kubectl": "cube control",
    "mkdir": "M K D I R",
    "stdin": "standard in",
    "stdout": "standard out",
    "systemd": "system D",
    "Saoirse": "Seersha",
    "Siobhan": "Shi vaughn",
}


def make_pattern(names: dict[str, str]) -> re.Pattern[str]:
    longest_first = sorted(names, key=len, reverse=True)
    any_name = "|".join(re.escape(name) for name in longest_first)
    return re.compile(rf"(?<!\w)(?:{any_name})(?!\w)")  # \b fails for ".env"


def allow_capital(names: dict[str, str]) -> dict[str, str]:
    """A sentence may start with "Kubectl"."""
    return names | {name[0].upper() + name[1:]: names[name] for name in names}


ALL_NAMES = allow_capital(SPOKEN_NAMES)
NAME = make_pattern(ALL_NAMES)


def fix_names(text: str) -> str:
    return NAME.sub(lambda match: ALL_NAMES[match[0]], text)
