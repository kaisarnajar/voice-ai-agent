from server.stt import Transcript


class QuestionText:
    def __init__(self):
        self.sure = ""
        self.guess = ""

    def add(self, transcript: Transcript) -> None:
        if transcript.is_final:
            self.sure = join(self.sure, transcript.text)
            self.guess = ""
        else:
            self.guess = transcript.text

    def read(self) -> str:
        return join(self.sure, self.guess)


def join(first: str, second: str) -> str:
    return f"{first} {second}".strip()
