"""Puts the texts of one question together while the user is still talking."""

from server.stt import Transcript


class QuestionText:
    """What the user has said so far: a sure part, and a guess at the end."""

    def __init__(self):
        self.sure = ""  # never changes any more
        self.guess = ""  # the next text replaces it

    def add(self, transcript: Transcript) -> None:
        if transcript.is_final:
            self.sure = join(self.sure, transcript.text)
            self.guess = ""  # the final text covers the same words
        else:
            self.guess = transcript.text

    def read(self) -> str:
        """The whole question so far."""
        return join(self.sure, self.guess)


def join(first: str, second: str) -> str:
    """Put a space between two texts. During silence, a text may be empty."""
    return f"{first} {second}".strip()
