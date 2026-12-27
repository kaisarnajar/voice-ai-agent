from itertools import cycle

LINES = (
    "Let me look that up.",
    "One moment, please.",
    "Let me check that for you.",
    "I'll have a quick look.",
)


class Fillers:
    """Short lines for a slow lookup, so the user does not wait in silence."""

    def __init__(self):
        self.lines = cycle(LINES)  # so the same line never comes twice in a row

    def get_next(self) -> str:
        return next(self.lines)
