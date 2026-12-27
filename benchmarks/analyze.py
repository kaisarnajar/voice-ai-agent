import argparse
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

TRACE_FILE = Path("traces.jsonl")
FEW_TURNS = 20  # with fewer, p95 is the slowest turn


@dataclass
class Step:
    name: str
    end: str  # the names of two marks
    start: str | None = None  # None: when the user stopped talking
    budget_p50: int | None = None  # milliseconds
    budget_p95: int | None = None


STEPS = [
    Step("Noticing the end", "end_noticed", budget_p50=300),
    Step("First words", "first_words", "end_noticed", budget_p50=300),
    Step("First sentence", "first_sentence", "first_words", budget_p50=200),
    Step("Voice", "first_audio", "first_sentence", budget_p50=200),
    Step("Browser", "browser_audio", "first_audio", budget_p50=100),
    Step("The answer", "answer_audio", "first_audio"),
    Step("Wait: first sound", "first_sound", budget_p50=800, budget_p95=1200),
    Step("Wait: real answer", "answer_audio"),
]


def find_percentile(values: list[int], percent: int) -> int:
    position = math.ceil(percent * len(values) / 100)
    return sorted(values)[position - 1]


def read_turns(lines: list[str]) -> tuple[list[dict], Counter]:
    turns = []
    skipped = Counter()
    for line in lines:
        try:
            turn = json.loads(line)
            if "call" in turn:
                check_turn(turn)
                turns.append(turn)
            else:
                skipped["old"] += 1
        except (ValueError, TypeError, KeyError, AttributeError):
            skipped["broken"] += 1
    return turns, skipped


def check_turn(turn: dict) -> None:
    counts = [turn.get("false_interruptions", 0), turn.get("dropped_drafts", 0)]
    numbers = [*counts, *turn["marks"].values()]
    are_numbers = all(type(number) is int for number in numbers)
    if not are_numbers or not isinstance(turn["status"], str):
        raise TypeError


def measure(step: Step, turns: list[dict]) -> list[int]:
    times = []
    for turn in turns:
        marks = turn["marks"]
        first_sound = marks.get("browser_audio", marks.get("first_audio"))
        end = first_sound if step.end == "first_sound" else marks.get(step.end)
        start = marks.get(step.start) if step.start else 0
        if start is not None and end is not None:
            times.append(end - start)
    return times


def make_row(step: Step, times: list[int]) -> str:
    p50, p95, p99 = [find_percentile(times, percent) for percent in (50, 95, 99)]
    row = f"{step.name:<18}{len(times):>6}{p50:>8}{p95:>8}{p99:>8}"
    problems = []
    if step.budget_p50 and p50 > step.budget_p50:
        problems.append(f"p50 is over {step.budget_p50}")
    if step.budget_p95 and p95 > step.budget_p95:
        problems.append(f"p95 is over {step.budget_p95}")
    return f"{row}  TOO SLOW: {', '.join(problems)}" if problems else row


def make_report(turns: list[dict], skipped: Counter) -> str:
    statuses = Counter(turn["status"] for turn in turns)
    counts = ", ".join(f"{count} {name}" for name, count in statuses.most_common())
    false_interruptions = sum(turn.get("false_interruptions", 0) for turn in turns)
    used_drafts = sum(turn.get("used_draft", False) for turn in turns)
    dropped_drafts = sum(turn.get("dropped_drafts", 0) for turn in turns)
    # Without this mark, the agent spoke first, or we do not know when the wait began.
    timed_turns = [turn for turn in turns if "end_noticed" in turn["marks"]]
    lines = [
        f"Turns:               {len(turns)} ({counts})",
        f"False interruptions: {false_interruptions}",
        f"Drafts:              {used_drafts} used, {dropped_drafts} dropped",
        f"Skipped lines:       {skipped['old']} old, {skipped['broken']} broken",
        f"Not timed:           {len(turns) - len(timed_turns)} (start of wait unknown)",
    ]
    all_times = [(step, measure(step, timed_turns)) for step in STEPS]
    rows = [make_row(step, times) for step, times in all_times if times]
    if rows:
        title = f"{'Milliseconds':<18}{'turns':>6}{'p50':>8}{'p95':>8}{'p99':>8}"
        lines += ["", title, *rows]
    if any(0 < len(times) < FEW_TURNS for _, times in all_times):
        note = f"With fewer than {FEW_TURNS} turns, p95 and p99 are the slowest turn."
        lines += ["", note]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Show how long the user waits.")
    parser.add_argument("file", nargs="?", type=Path, default=TRACE_FILE)
    file = parser.parse_args().file
    try:
        lines = file.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        sys.exit(f"We cannot read {file}. Talk to the agent first, and try again.")

    turns, skipped = read_turns(lines)
    if not turns:
        sys.exit(f"There are no turns in {file} that we can measure.")
    print(make_report(turns, skipped))


if __name__ == "__main__":
    main()
