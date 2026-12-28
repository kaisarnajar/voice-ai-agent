import re

SYMBOLS = {"@": "at", ".": "dot", "_": "underscore", "-": "dash", "+": "plus"}
SITE = r"[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})"

EMAIL = re.compile(rf"[^\W_][\w.+-]{{0,63}}@{SITE}+", re.IGNORECASE)
WEB_LINK = re.compile(
    rf"(?:https?://(?:www\.)?|www\.)({SITE}*)(?::\d+)?([/?#]\S*)?", re.IGNORECASE
)
MARKS_AFTER_LINK = ".,;:!?)]>*_~\"'”’"


def speak_addresses(text: str) -> str:
    """As in "my underscore name at example dot com"."""
    text = WEB_LINK.sub(speak_site, text)
    return EMAIL.sub(lambda match: speak_symbols(match[0]), text)


def speak_site(match: re.Match[str]) -> str:
    """The rest of a link is on the screen, and nobody wants to hear it."""
    site, path = match.groups(default="")
    marks = path[len(path.rstrip(MARKS_AFTER_LINK)) :]
    return speak_symbols(site) + marks


def speak_symbols(address: str) -> str:
    for symbol, word in SYMBOLS.items():
        address = address.replace(symbol, f" {word} ")
    return " ".join(address.split())
