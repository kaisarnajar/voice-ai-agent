"""Cuts the agent's answer into sentences while it is still being written."""

import re

# A sentence ends with one of . ? ! and then a space or a new line.
# A closing quote or bracket may stand between them, as in: He said "Yes." Then
END_OF_SENTENCE = re.compile(r"""[.?!]["'”’)\]]*\s""")


class SentenceSplitter:
    """Collects pieces of text and gives back each sentence when it is complete."""

    def __init__(self):
        self.text = ""  # what does not belong to a finished sentence yet

    def add(self, piece: str) -> list[str]:
        """Add the next piece. Returns the sentences that are now complete."""
        self.text += piece
        sentences = []
        # A dot at the very end is not enough: "3." may still become "3.14".
        while end := END_OF_SENTENCE.search(self.text):
            sentence = self.text[: end.end()]
            sentences.append(sentence.strip())
            self.text = self.text[end.end() :]
        return sentences

    def finish(self) -> str:
        """The answer is complete. Returns the last sentence, or empty text."""
        rest = self.text.strip()
        self.text = ""
        return rest
