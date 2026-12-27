from itertools import cycle

LOOKUP_LINES = (
    "Let me look that up.",
    "One moment, please.",
    "Let me check that for you.",
    "I'll have a quick look.",
)
WAITING_LINES = ("Just a moment.", "Let me see.", "Give me a second.")
PROGRESS_LINES = (
    "I'm still working on it.",
    "This is taking a little longer.",
    "Thanks for waiting. One more moment.",
)


class Fillers:
    """Short lines, so the user does not wait in silence."""

    def __init__(self):
        # In a cycle, the same line never comes twice in a row.
        self.lookup = cycle(LOOKUP_LINES)
        self.waiting = cycle(WAITING_LINES)
        self.progress = cycle(PROGRESS_LINES)
