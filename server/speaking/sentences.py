import re

from server.speaking.code_blocks import FIRST_LINE, find_code_end

# One of . ? ! (and maybe a closing quote) before a space, or a new line.
POSSIBLE_END = re.compile(r"""[.?!]["'”’)\]]*\s|\n""")

ABBREVIATIONS = {
    "dr.", "mr.", "mrs.", "ms.", "prof.", "st.", "vs.", "e.g.", "i.e.", "rs.",
}  # fmt: skip

LIST_NUMBER = re.compile(r"\d{1,2}\.")  # as in "1. Open the app"

MAX_LENGTH = 200  # letters, so the voice does not wait too long


class SentenceSplitter:
    def __init__(self):
        self.text = ""

    def add(self, piece: str) -> list[str]:
        self.text += piece
        sentences = []
        while end := find_end(self.text):
            sentence = self.text[:end].strip()
            self.text = self.text[end:]
            if sentence:
                sentences.append(sentence)
        return sentences

    def finish(self) -> str:
        rest = self.text.strip()
        self.text = ""
        return rest


def find_end(text: str) -> int | None:
    # A dot at the very end is not enough: "3." may still become "3.14".
    for match in POSSIBLE_END.finditer(text[:MAX_LENGTH]):
        if "\n" in match.group():
            return find_line_end(text, match.end())
        words = text[: match.start() + 1].split()
        if not is_abbreviation_or_list_number(words):
            return match.end()

    if len(text) > MAX_LENGTH:
        return find_cut(text)
    return None


def find_line_end(text: str, line_end: int) -> int | None:
    code_start = FIRST_LINE.search(text[:line_end])
    if code_start is None:
        return line_end
    if code_start.start() > 0:
        return code_start.start()  # first the words before the code
    return find_code_end(text, code_start)


def is_abbreviation_or_list_number(words: list[str]) -> bool:
    if len(words) == 1 and LIST_NUMBER.fullmatch(words[0]):
        return True
    last_word = words[-1].lstrip("(\"'“‘[")
    return last_word.lower() in ABBREVIATIONS


def find_cut(text: str) -> int | None:
    # A comma in the first half would make a very short part.
    comma = text.rfind(", ", MAX_LENGTH // 2, MAX_LENGTH)
    if comma != -1:
        return comma + 1
    space = text.rfind(" ", 1, MAX_LENGTH)
    if space != -1:
        return space
    if "://" in text[:MAX_LENGTH]:  # a long link stays in one piece
        link_end = re.search(r"(?<=\S)\s", text)
        return link_end.start() if link_end else None
    return MAX_LENGTH
