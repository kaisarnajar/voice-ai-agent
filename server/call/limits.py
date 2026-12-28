from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from server.records.cost import find_costs, load_prices, read_calls
from server.records.usage import Usage


class Refusal(StrEnum):
    """Why a call may not start. The page knows these names too."""

    TOO_MANY_CALLS = "too_many_calls"
    SPENDING_LIMIT = "spending_limit"


@dataclass
class RunningCall:
    start_time: datetime
    usage: Usage  # it still grows


class Limits:
    """All calls of the server share this. The costs are an estimate."""

    def __init__(self, max_calls: int = 3, max_dollars_per_day: float = 3):
        self.max_calls = max_calls
        self.max_dollars_per_day = max_dollars_per_day
        self.prices = load_prices()["prices"]
        self.running: dict[str, RunningCall] = {}
        self.spent: Counter = Counter()  # by the day on which a call started

    def add_saved_calls(self, folder: Path) -> None:
        """After a restart, the files of today are all that we know."""
        today = read_today()
        files = list(folder.glob(f"{today}_*.json"))
        calls, _ = read_calls(files, self.prices)
        self.spent[today] += sum(call["costs"].total() for call in calls)

    def find_refusal(self) -> Refusal | None:
        if len(self.running) >= self.max_calls:
            return Refusal.TOO_MANY_CALLS
        if self.get_spent_today() >= self.max_dollars_per_day:
            return Refusal.SPENDING_LIMIT
        return None

    def get_spent_today(self) -> float:
        today = read_today()
        running_costs = [
            self.find_cost(call)
            for call in self.running.values()
            if str(call.start_time.date()) == today
        ]
        return self.spent[today] + sum(running_costs)

    def start_call(self, call_id: str, start_time: datetime, usage: Usage) -> None:
        self.running[call_id] = RunningCall(start_time, usage)

    def end_call(self, call_id: str) -> None:
        call = self.running.pop(call_id)
        self.spent[str(call.start_time.date())] += self.find_cost(call)

    def find_cost(self, call: RunningCall) -> float:
        seconds = (datetime.now().astimezone() - call.start_time).total_seconds()
        usage = asdict(call.usage) | {"call_seconds": seconds}
        return find_costs(usage, self.prices).total()


def read_today() -> str:
    return f"{datetime.now():%Y-%m-%d}"  # as in the names of the saved calls
