import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

CALL_FOLDER = Path("calls")
PRICE_FILE = Path(__file__).parent / "prices.json"
NOTE = """\
This is an estimate. Tokens of answers and drafts that were stopped early are partly
missing. Free credits, taxes and rounding are not included. If your .env file names
other models than these, the real cost is different."""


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


def make_row(name: str, minutes: float, cost: float) -> str:
    return f"{name:<44}{minutes:>9.2f}{cost:>10.4f}{cost / minutes:>12.4f}"


def make_report(calls: list[dict], skipped: Counter, settings: dict) -> str:
    all_minutes = sum(call["minutes"] for call in calls)
    all_costs = Counter()
    for call in calls:
        all_costs.update(call["costs"])

    title = f"{'minutes':>9}{'cost':>10}{'per minute':>12}"
    lines = [
        f"Calls:         {len(calls)}",
        f"Skipped files: {skipped['old']} old, {skipped['broken']} broken",
        f"Not counted:   {skipped['empty']} calls of 0 seconds",
        "",
        f"{'All calls, in ' + settings['currency']:<44}{title}",
        *(make_row(part, all_minutes, cost) for part, cost in all_costs.items()),
        make_row("Total", all_minutes, all_costs.total()),
        "",
        f"{'Each call':<44}{title}",
    ]
    for call in calls:
        lines.append(make_row(call["name"], call["minutes"], call["costs"].total()))
    lines += ["", NOTE, "", f"Prices of {settings['read_on']}, {settings['plan']}:"]
    lines += [f"- {price['part']}: {price['product']}" for price in settings["prices"]]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show what the saved calls cost.")
    parser.add_argument("path", nargs="?", type=Path, default=CALL_FOLDER)
    parser.add_argument("--prices", type=Path, default=PRICE_FILE)
    options = parser.parse_args()

    path = options.path
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    settings = json.loads(options.prices.read_text(encoding="utf-8"))
    calls, skipped = read_calls(files, settings["prices"])
    if not calls:
        sys.exit(f"There are no calls in {path} that we can count.")
    print(make_report(calls, skipped, settings))


if __name__ == "__main__":
    main()
