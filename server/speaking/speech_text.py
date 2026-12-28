import re
from dataclasses import dataclass

from server.speaking.addresses import speak_addresses
from server.speaking.code_blocks import is_code_block
from server.speaking.dates import name_months
from server.speaking.ids import speak_ids
from server.speaking.money import speak_amounts
from server.speaking.pronounce import fix_names

CODE_LINE = "The code is on the screen."

LINE_START = re.compile(r"^(?:(?:#{1,6}|>)\s+)+")  # as in "## Tea" or "> Tea"
# A number stays, because it sounds right. "- 5 degrees" may be a minus.
BULLET = re.compile(r"^(?:-\s+(?!\d)|[*•]\s+)")
LIST_ITEM = re.compile(r"^(?:[-*•]|\d{1,2}[.)])\s+\S")
END_MARK = re.compile(r"""[.?!:;,…]["'”’)\]]*$""")
# As in "[tea](https://a.b/tea_(drink))", and with "!" in front for an image.
LINK = re.compile(r"!?\[([^\[\]]*)\]\((?:[^()]|\([^()]*\))*\)")
# Only around whole words, so "snake_case", "2 * 3" and web addresses are safe.
BOLD = re.compile(r"(?<![\w/=])(\*\*|__|~~)(?=\S)(.+?)(?<=\S)\1(?!\w)")
ITALIC = re.compile(r"(?<![\w/=*])([*_])(?=[^\s*])(.+?)(?<=[^\s*])\1(?![\w*])")
# Left over when the bold part goes on in another sentence.
LONE_START = re.compile(
    r"(?<![\w/=*])(?:\*{2,3}(?!kwargs\b)|__|~~)(?=[^\W\d]|[\"'“‘(])"
)
LONE_END = re.compile(r"(?<=[^\s*])(?:\*{2,3}|__|~~)(?=[\s.,;:!?)]|$)")
# Without the music signs, as in "C♯". The second part is left over from "1️⃣".
EMOJI = re.compile(
    " ?[\U0001f000-\U0001fbff\u2600-\u266c\u2670-\u27bf\u2b00-\u2bff\u231a-\u23ff]"
    "[\ufe0f\u200d\U000e0020-\U000e007f]*|[\ufe0f\u20e3]"
)
SHARP = re.compile(r"\b([A-G])#(?!\w)")  # as in "C#" or "F# minor"


@dataclass(frozen=True)
class SpeechRules:
    """What our settings say about the spoken form."""

    date_order: str = "dmy"  # or "mdy"


DEFAULT_RULES = SpeechRules()


def make_speakable(text: str, rules: SpeechRules = DEFAULT_RULES) -> str:
    """Only for the voice. The page and the memory keep the written text."""
    if is_code_block(text):
        return CODE_LINE
    text = LINE_START.sub("", text)
    is_list_item = LIST_ITEM.match(text)
    text = LINK.sub(r"\1", BULLET.sub("", text))
    text = text.replace("`", "")
    text = speak_addresses(text)  # first, so no other rule can change them
    text = remove_markdown(text)
    text = EMOJI.sub("", text)
    text = name_months(text, rules.date_order)
    text = speak_amounts(text)
    text = speak_ids(text)
    text = SHARP.sub(r"\1 sharp", text)
    text = fix_names(text)
    text = text.strip()
    if is_list_item and not END_MARK.search(text):
        return f"{text}."
    return text


def remove_markdown(text: str) -> str:
    text = BOLD.sub(r"\2", text)
    text = ITALIC.sub(r"\2", text)
    text = LONE_START.sub("", text)
    return LONE_END.sub("", text)


def has_words(text: str) -> bool:
    return any(letter.isalnum() for letter in text)
