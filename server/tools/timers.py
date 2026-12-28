import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from server.thinking.memory import read_local_time
from server.tools.registry import Tool, ToolError

LONGEST_SECONDS = 24 * 60 * 60
MOST_TIMERS = 20
TEXT = {
    "type": "string",
    "description": "What it is for, in a few words, for example call the doctor",
}


@dataclass
class Timer:
    text: str
    ends_at: datetime
    task: asyncio.Task


class Timers:
    """They live as long as the page is open."""

    def __init__(
        self,
        on_end: Callable[[str], Awaitable[None]],
        clock: Callable[[], datetime] = read_local_time,
    ):
        self.on_end = on_end
        self.clock = clock
        self.timers: dict[int, Timer] = {}
        self.newest_number = 0

    async def get_time(self) -> dict:
        return {"now": describe(self.clock())}

    async def start_timer(self, seconds: int, text: str) -> dict:
        return self.add(seconds, text, f"Time is up: {text}.")

    async def set_reminder(self, time: str, text: str) -> dict:
        seconds = find_seconds_until(time, self.clock())
        return self.add(seconds, text, f"Here is your reminder: {text}.")

    async def list_timers(self) -> dict:
        timers = [
            {"number": number, "text": timer.text, "ends": describe(timer.ends_at)}
            for number, timer in self.timers.items()
        ]
        return {"now": describe(self.clock()), "timers": timers}

    async def cancel_timer(self, number: int) -> dict:
        timer = self.timers.pop(number, None)
        if timer is None:
            raise ToolError(f"There is no timer {number}. Use list_timers first.")
        timer.task.cancel()
        return {"status": "cancelled", "text": timer.text}

    def add(self, seconds: float, text: str, announcement: str) -> dict:
        if not 0 < seconds <= LONGEST_SECONDS:
            raise ToolError("The time must be between one second and 24 hours.")
        if len(self.timers) >= MOST_TIMERS:
            raise ToolError("There are too many timers. Cancel one first.")

        self.newest_number += 1
        number = self.newest_number
        ends_at = self.clock() + timedelta(seconds=seconds)
        task = asyncio.create_task(self.wait(number, seconds, announcement))
        self.timers[number] = Timer(text, ends_at, task)
        return {"status": "started", "number": number, "ends": describe(ends_at)}

    async def wait(self, number: int, seconds: float, announcement: str) -> None:
        await asyncio.sleep(seconds)
        await self.on_end(announcement)
        self.timers.pop(number, None)

    def close(self) -> None:
        for timer in self.timers.values():
            timer.task.cancel()
        self.timers.clear()


def find_seconds_until(time: str, now: datetime) -> float:
    try:
        wanted = datetime.strptime(time, "%H:%M")
    except ValueError:
        raise ToolError("Give the time as hours and minutes, like 17:30.") from None
    ends_at = now.replace(
        hour=wanted.hour, minute=wanted.minute, second=0, microsecond=0
    )
    if ends_at <= now:
        ends_at += timedelta(days=1)
    return (ends_at - now).total_seconds()


def describe(time: datetime) -> str:
    return time.strftime("%A, %d %B %Y, %H:%M:%S")


def create_timer_tools(timers: Timers) -> list[Tool]:
    return [
        Tool(
            name="get_time",
            description="Get the time now. You do not know it without this tool.",
            inputs={},
            run=timers.get_time,
        ),
        Tool(
            name="start_timer",
            description=(
                "Start a timer, or remind the user after some time, for example in "
                "ten minutes. The agent speaks when the time is up."
            ),
            inputs={
                "seconds": {"type": "integer", "description": "For example 600"},
                "text": TEXT,
            },
            run=timers.start_timer,
            only_reads=False,
        ),
        Tool(
            name="set_reminder",
            description=(
                "Remind the user at a time of the day, within the next 24 hours. "
                "The page must stay open until then."
            ),
            inputs={
                "time": {
                    "type": "string",
                    "description": "Hours and minutes, with 24 hours, for example 17:30",
                },
                "text": TEXT,
            },
            run=timers.set_reminder,
            only_reads=False,
        ),
        Tool(
            name="list_timers",
            description="List the running timers and reminders, with their numbers.",
            inputs={},
            run=timers.list_timers,
        ),
        Tool(
            name="cancel_timer",
            description="Cancel one timer or reminder.",
            inputs={
                "number": {"type": "integer", "description": "Its number in the list"}
            },
            run=timers.cancel_timer,
            only_reads=False,
        ),
    ]
