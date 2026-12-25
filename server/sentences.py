"""Cuts the agent's answer into sentences while it is still being written."""

import re

# A sentence may end with one of . ? ! and then a space, or with a new line (\n).
# A closing quote or bracket may stand before the space: He said "Yes." Then
POSSIBLE_END = re.compile(r"""[.?!]["'”’)\]]*\s|\n""")

# The dot after these words does not end a sentence.
ABBREVIATIONS = {"dr.", "mr.", "mrs.", "ms.", "prof.", "st.", "vs.", "e.g.", "i.e."}

# The number of a list item, as in "1. Open the app".
LIST_NUMBER = re.compile(r"\d{1,2}\.")

# The voice should not wait too long, so we cut a sentence that has more letters.
MAX_LENGTH = 200


class SentenceSplitter:
    """Collects pieces of text and gives back each sentence when it is complete."""

    def __init__(self):
        self.text = ""  # what does not belong to a finished sentence yet

    def add(self, piece: str) -> list[str]:
        """Add the next piece. Returns the sentences that are now complete."""
        self.text += piece
        sentences = []
        while end := find_end(self.text):
            sentence = self.text[:end].strip()
            self.text = self.text[end:]
            if sentence:  # an empty line gives no sentence
                sentences.append(sentence)
        return sentences

    def finish(self) -> str:
        """The answer is complete. Returns the last sentence, or empty text."""
        rest = self.text.strip()
        self.text = ""
        return rest


def find_end(text: str) -> int | None:
    """Where does the first sentence end? None means that it is not complete."""
    # A dot at the very end is not enough: "3." may still become "3.14".
    for match in POSSIBLE_END.finditer(text[:MAX_LENGTH]):
        if "\n" in match.group():
            return match.end()
        words = text[: match.start() + 1].split()
        if not is_only_a_dot(words):
            return match.end()

    if len(text) > MAX_LENGTH:
        return find_cut(text)
    return None


def is_only_a_dot(words: list[str]) -> bool:
    """Does the last word have a dot that does not end the sentence?"""
    if len(words) == 1 and LIST_NUMBER.fullmatch(words[0]):
        return True
    last_word = words[-1].lstrip("(\"'“‘[")
    return last_word.lower() in ABBREVIATIONS


def find_cut(text: str) -> int:
    """Find a good place to cut a long sentence: a comma, or else a space."""
    # A comma in the first half would make a very short part, so we skip it.
    comma = text.rfind(", ", MAX_LENGTH // 2, MAX_LENGTH)
    if comma != -1:
        return comma + 1
    space = text.rfind(" ", 1, MAX_LENGTH)
    if space != -1:
        return space
    return MAX_LENGTH
