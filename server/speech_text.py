import re

LINE_START = re.compile(r"^(?:(?:#{1,6}|>)\s+)+")  # as in "## Tea" or "> Tea"
# As in "[tea](https://a.b/tea_(drink))", and with "!" in front for an image.
LINK = re.compile(r"!?\[([^\[\]]*)\]\((?:[^()]|\([^()]*\))*\)")
CODE = re.compile(r"`+([^`]+)`+")  # as in "`print`"
# Only around whole words, so "snake_case", "2 * 3" and web addresses are safe.
BOLD = re.compile(r"(?<![\w/=])(\*\*|__|~~)(?=\S)(.+?)(?<=\S)\1(?!\w)")
ITALIC = re.compile(r"(?<![\w/=])([*_])(?=\S)(.+?)(?<=\S)\1(?!\w)")
# Without the music signs, as in "C♯". The second part is left over from "1️⃣".
EMOJI = re.compile(
    " ?[\U0001f000-\U0001fbff\u2600-\u266c\u2670-\u27bf\u2b00-\u2bff\u231a-\u23ff]"
    "[\ufe0f\u200d\U000e0020-\U000e007f]*|[\ufe0f\u20e3]"
)
SHARP = re.compile(r"\b([A-G])#(?!\w)")  # as in "C#" or "F# minor"


def make_speakable(text: str) -> str:
    """Only for the voice. The page and the memory keep the written text."""
    text = remove_markdown(text)
    text = EMOJI.sub("", text)
    text = SHARP.sub(r"\1 sharp", text)
    return text.strip()


def remove_markdown(text: str) -> str:
    text = LINE_START.sub("", text)
    text = LINK.sub(r"\1", text)
    text = CODE.sub(r"\1", text)
    text = BOLD.sub(r"\2", text)
    return ITALIC.sub(r"\2", text)


def has_words(text: str) -> bool:
    return any(letter.isalnum() for letter in text)
