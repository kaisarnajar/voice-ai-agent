from collections import Counter

MOST_TRIES = 3
STOP_ASKING = (
    f"This has failed {MOST_TRIES} times, so do not ask for it again. "
    "Say what is wrong, and where the user can check it. "
    "Offer other help only if one of your tools can really do it."
)


class Corrections:
    """Counts how often the user gave us something wrong, for example a number."""

    def __init__(self):
        self.failed_tries: Counter[str] = Counter()
        self.failed_now: set[str] = set()  # during this question

    def start_question(self) -> None:
        self.failed_now.clear()

    def add_failure(self, topic: str) -> None:
        if topic not in self.failed_now:  # two wrong numbers at once are one try
            self.failed_now.add(topic)
            self.failed_tries[topic] += 1

    def add_success(self, topic: str) -> None:
        del self.failed_tries[topic]

    def must_stop(self, topic: str) -> bool:
        return self.failed_tries[topic] >= MOST_TRIES
