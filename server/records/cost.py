import json
import math
from collections import Counter
from pathlib import Path

PRICE_FILE = Path(__file__).parent / "prices.json"


def load_prices(file: Path = PRICE_FILE) -> dict:
    return json.loads(file.read_text(encoding="utf-8"))


def read_calls(files: list[Path], prices: list[dict]) -> tuple[list[dict], Counter]:
    calls = []
    skipped = Counter()
    for file in files:
        try:
            call = json.loads(file.read_text(encoding="utf-8"))
            if call.get("usage") is None:
                skipped["old"] += 1
                continue
            usage = call["usage"] | {"call_seconds": call["seconds"]}
            check_numbers([usage[price["usage"]] for price in prices])
            if call["seconds"] == 0:
                skipped["empty"] += 1
            else:
                minutes = call["seconds"] / 60
                costs = find_costs(usage, prices)
                calls.append({"name": file.stem, "minutes": minutes, "costs": costs})
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            skipped["broken"] += 1
    return calls, skipped


def check_numbers(numbers: list) -> None:
    for number in numbers:
        if type(number) not in (int, float) or not 0 <= number < math.inf:
            raise TypeError


def find_costs(usage: dict, prices: list[dict]) -> Counter:
    """How much each part of a call costs."""
    costs = Counter()
    for price in prices:
        costs[price["part"]] += usage[price["usage"]] / price["per"] * price["price"]
    return costs
