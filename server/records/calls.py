import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from server.call.end_reason import EndReason
from server.call.limits import Limits, Refusal
from server.call.turn import Turn
from server.log import logger
from server.records.usage import Usage
from server.speaking.spoken_answer import keep_heard

CALL_FOLDER = Path("calls")


class CallLog:
    """Saves one file for each call, from Start to its end."""

    def __init__(
        self, call_id: str, usage: Usage, limits: Limits, folder: Path = CALL_FOLDER
    ):
        self.call_id = call_id  # as in the traces
        self.usage = usage
        self.limits = limits
        self.folder = folder
        self.start_time: datetime | None = None  # None: no call is running
        self.started_at = 0.0  # the same moment, on the clock of the traces
        self.lines: list[dict] = []
        # In a thread, so the sound does not wait for the disk.
        self.writer = ThreadPoolExecutor(max_workers=1)

    def start(self) -> None:
        if self.start_time is None:
            self.start_time = datetime.now().astimezone()
            self.started_at = time.perf_counter()
            self.lines = []
            self.limits.start_call(self.call_id, self.start_time, self.usage)

    def find_refusal(self) -> Refusal | None:
        is_running = self.start_time is not None  # it has its place already
        return None if is_running else self.limits.find_refusal()

    def add_user_text(self, text: str) -> None:
        if text:
            self.add_line(time.perf_counter(), "user", text)

    def add_reply(self, turn: Turn, heard_seconds: float) -> None:
        if "first_audio" not in turn.trace.marks:  # nobody heard a word
            return
        answer = turn.answer
        text = keep_heard(answer.sentences, answer.sentence_ends, heard_seconds)
        sound_start = turn.trace.started_at + turn.trace.marks["first_audio"] / 1000
        tools = [
            call.tool_name
            for tool_round in turn.tool_rounds
            for call in tool_round.request.tool_calls
        ]
        self.add_line(sound_start, "agent", text, tools)

    def add_line(
        self, moment: float, who: str, text: str, tools: list[str] | None = None
    ) -> None:
        line = {"at": round(moment - self.started_at, 1), "who": who, "text": text}
        if tools:
            line["tools"] = tools
        self.lines.append(line)

    def finish(self, reason: EndReason) -> None:
        if self.start_time is None:  # it has ended already
            return
        self.limits.end_call(self.call_id)
        logger.info("The call has ended: %s", reason)
        call = {
            "call": self.call_id,
            "started": self.start_time.isoformat(timespec="seconds"),
            "seconds": round(time.perf_counter() - self.started_at, 1),
            "end_reason": reason,
            "usage": self.usage.take(),
            "transcript": sorted(self.lines, key=lambda line: line["at"]),
        }
        # Two calls of one page can start in the same second.
        name = f"{self.start_time:%Y-%m-%d_%H-%M-%S-%f}_{self.call_id}.json"
        self.start_time = None
        self.writer.submit(self.write, self.folder / name, call)

    def write(self, path: Path, call: dict) -> None:
        try:
            path.parent.mkdir(exist_ok=True)
            text = json.dumps(call, indent=2, ensure_ascii=False)
            path.write_text(text + "\n", encoding="utf-8")
        except OSError as error:
            logger.warning("Cannot save the call: %s", error)

    async def close(self) -> None:
        await asyncio.to_thread(self.writer.shutdown)
