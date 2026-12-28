import argparse
import asyncio
import sys
from pathlib import Path

from benchmarks.caller import (
    QUESTION_FILE,
    CallError,
    Interrupter,
    Overlap,
    Reply,
    call,
    read_sound,
    talk,
    wait_for_end,
)

SERVER_URL = "ws://localhost:8000/ws"


def show(reply: Reply) -> None:
    print(f"Question: {reply.question}")
    print(f"Answer:   {reply.answer}")
    print(f"Delay:    {reply.delay_ms:.0f} ms from the end of the question")
    if "answer_audio" in reply.marks:
        seconds = reply.marks["answer_audio"] / 1000
        print(f"          A short line came first, the answer after {seconds:.1f} s")
    print("Finished on the server after:")
    for name, milliseconds in reply.marks.items():
        print(f"  {name:<14} {milliseconds:.0f} ms")
    print()


def show_overlap(result: Overlap) -> None:
    if result.paused_after_ms is not None:
        print(f"Paused:   {result.paused_after_ms:.0f} ms after we started to speak")
    if result.stopped_after_ms is None:
        print("Stopped:  no, the agent finished its answer")
    else:
        print(f"Stopped:  {result.stopped_after_ms:.0f} ms after we started to speak")
    if result.next_question:
        print(f"Question: {result.next_question}")
        print(f"Answer:   {result.next_answer}")


async def run(options: argparse.Namespace) -> None:
    if options.idle:
        for moment in await call(options.url, wait_for_end):
            print(f"{moment.seconds:5.1f} s  {moment.text}")
        return

    question = read_sound(options.file)
    if options.over is None:
        sounds = [question, *map(read_sound, options.then)]
        for reply in await call(options.url, lambda ws: talk(ws, sounds)):
            show(reply)
        return

    words = read_sound(options.over)
    show_overlap(
        await call(
            options.url,
            lambda ws: Interrupter(ws, question, words, options.after).run(),
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Talk to the voice server.")
    parser.add_argument("file", nargs="?", type=Path, default=QUESTION_FILE)
    parser.add_argument("--url", default=SERVER_URL)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--over", type=Path, help="speak this file over the answer")
    action.add_argument(
        "--then",
        type=Path,
        nargs="+",
        default=[],
        help="speak these files next, each one after the answer before it",
    )
    action.add_argument(
        "--idle",
        action="store_true",
        help="say nothing after the greeting, until the server ends the call",
    )
    parser.add_argument(
        "--after", type=float, default=2.0, help="seconds of the answer to wait first"
    )
    options = parser.parse_args()

    try:
        asyncio.run(run(options))
    except CallError as error:
        sys.exit(f"The call failed. {error}")


if __name__ == "__main__":
    main()
