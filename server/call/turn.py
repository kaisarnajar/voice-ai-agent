import asyncio
from collections.abc import Sequence
from contextlib import aclosing
from dataclasses import replace

from server.call.answer_voice import AnswerVoice
from server.call.page import Page
from server.records.trace import Trace
from server.services import Services
from server.speaking.code_blocks import is_code_block
from server.speaking.fillers import Fillers
from server.speaking.sentences import SentenceSplitter
from server.speaking.speech_text import has_words, make_speakable
from server.speaking.spoken_answer import SpokenAnswer
from server.thinking.llm import (
    AnswerCutOff,
    LLMRequest,
    ToolCall,
    ToolRequest,
    ToolResult,
    ToolRound,
)
from server.thinking.memory import make_message
from server.thinking.prompts import ANSWER_NOW
from server.thinking.speculation import Drafts
from server.tools.runner import ToolRunner

NOT_STARTED = {"status": "Not done, because the user interrupted."}
MOST_TOOL_ROUNDS = 3  # for one question
FIRST_LINE_AFTER = 2.0  # seconds, so a quick lookup needs no line
NEXT_LINE_AFTER = 8.0  # seconds after the last sentence


class Turn:
    """Writes one answer, with the tools that it needs. AnswerVoice reads it aloud."""

    def __init__(
        self,
        reply_id: int,
        question: str,
        services: Services,
        drafts: Drafts,
        tool_runner: ToolRunner,
        fillers: Fillers,
        page: Page,
        trace: Trace,
    ):
        self.reply_id = reply_id
        self.question = question
        self.services = services
        self.agent = services.agent
        self.drafts = drafts
        self.tool_runner = tool_runner
        self.fillers = fillers
        self.page = page
        self.trace = trace
        self.has_new_sentence = asyncio.Event()
        self.answer = SpokenAnswer(services.speech_rules)
        self.voice = AnswerVoice(reply_id, self.answer, services, page, trace)
        self.tool_rounds: list[ToolRound] = []
        self.is_remembered = True

    async def run(self, request: LLMRequest) -> None:
        await self.page.show_question(self.question)

        # If one task fails, the other one stops too.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.voice.speak())
            silence_filler = tasks.create_task(self.fill_silence())
            await self.write(request)
            silence_filler.cancel()

    async def announce(self, text: str) -> None:
        await self.page.show_question("")
        splitter = SentenceSplitter()
        for sentence in [*splitter.add(text), splitter.finish()]:
            await self.hand_over(sentence)

        clip = self.services.canned_audio.get_clip(text)
        if clip:
            await self.voice.play_clip(clip)
        else:
            self.voice.add_end()
            await self.voice.speak()

    async def write(self, request: LLMRequest) -> None:
        self.tool_runner.corrections.start_question()
        confirmed_call = self.tool_runner.take_confirmed_call(self.question)
        if confirmed_call:
            request = await self.run_confirmed(request, confirmed_call)

        while tool_request := await self.write_sentences(request):
            goodbye_start = self.answer.final_start
            self.answer.start_final_part()
            await self.introduce_lookup(tool_request.tool_calls)
            tool_round = await self.run_tools(tool_request)
            if self.tool_runner.question:
                await self.hand_over(self.tool_runner.question)
                break
            if self.tool_runner.has_ended_call:
                self.keep_goodbye(goodbye_start)
                break
            request = self.add_tool_round(request, tool_round)

        if not self.answer.get_final_sentences():
            has_ended = self.tool_runner.has_ended_call
            await self.hand_over(
                self.agent.lines["goodbye"] if has_ended else self.agent.apology
            )
        self.trace.mark("llm_done")
        self.voice.add_end()

    def keep_goodbye(self, start: int) -> None:
        """The text before the tool call is the answer, and nothing comes after it."""
        self.answer.final_start = start
        request = self.tool_rounds[-1].request
        request.text = ""  # so that it is not in the memory twice

    async def introduce_lookup(self, tool_calls: Sequence[ToolCall]) -> None:
        has_said_something = bool(self.answer.sentences)
        if self.tool_runner.has_slow_tool(tool_calls) and not has_said_something:
            await self.say_filler(next(self.fillers.lookup))

    async def fill_silence(self) -> None:
        seconds = FIRST_LINE_AFTER
        while True:
            try:
                await asyncio.wait_for(self.has_new_sentence.wait(), seconds)
            except TimeoutError:
                await self.say_waiting_line()
            self.has_new_sentence.clear()
            seconds = NEXT_LINE_AFTER

    async def say_waiting_line(self) -> None:
        if self.answer.get_final_sentences():
            return  # the answer has begun
        has_said_something = bool(self.answer.sentences)
        lines = self.fillers.progress if has_said_something else self.fillers.waiting
        await self.say_filler(next(lines))

    async def run_confirmed(self, request: LLMRequest, call: ToolCall) -> LLMRequest:
        call = replace(call, call_id=f"{call.call_id}_confirmed")
        tool_round = await self.run_tools(ToolRequest("", [call]), has_yes=True)
        return self.add_tool_round(request, tool_round)

    async def run_tools(self, request: ToolRequest, has_yes: bool = False) -> ToolRound:
        calls = request.tool_calls
        self.tool_runner.is_only_call = len(calls) == 1
        activity = self.tool_runner.describe_activity(calls, has_yes)
        await self.page.show_activity(activity)
        if self.tool_runner.only_read(calls):
            tool_round = ToolRound(request, await self.tool_runner.run_all(calls))
            self.tool_rounds.append(tool_round)
            return tool_round

        results = [ToolResult(call.call_id, NOT_STARTED) for call in calls]
        tool_round = ToolRound(request, results)
        # Remembered before it runs, because the user may interrupt it.
        self.tool_rounds.append(tool_round)
        await self.tool_runner.run_in_order(calls, results, has_yes)
        return tool_round

    def add_tool_round(self, request: LLMRequest, tool_round: ToolRound) -> LLMRequest:
        messages = [*request.messages, tool_round]
        can_use_tools = len(self.tool_rounds) < MOST_TOOL_ROUNDS
        if not can_use_tools:
            # Without this, the model may answer with nothing.
            messages.append(make_message("user", ANSWER_NOW))
        return replace(request, messages=messages, can_use_tools=can_use_tools)

    async def write_sentences(self, request: LLMRequest) -> ToolRequest | None:
        splitter = SentenceSplitter()
        tool_request = None
        try:
            async with aclosing(self.drafts.stream_reply(request, self.trace)) as reply:
                async for piece in reply:
                    if isinstance(piece, ToolRequest):
                        tool_request = piece
                        continue
                    self.trace.mark_first("first_words")
                    for sentence in splitter.add(piece):
                        await self.hand_over(sentence)
            last_sentence = splitter.finish()
        except AnswerCutOff:
            last_sentence = splitter.finish()
            if not is_code_block(last_sentence):
                last_sentence = ""  # it stops in the middle, so we leave it out

        if last_sentence:
            await self.hand_over(last_sentence)
        return tool_request if request.can_use_tools else None

    async def hand_over(self, sentence: str) -> None:
        await self.page.show_activity("")  # the answer has begun
        speakable = make_speakable(sentence, self.services.speech_rules)
        if not has_words(speakable):  # as in "---" or an emoji
            await self.page.show_sentence(sentence)
            return
        self.answer.sentences.append(sentence)
        await self.send(sentence)

    async def say_filler(self, line: str) -> None:
        self.answer.sentences.append(line)
        self.answer.start_final_part()  # the line is not a part of the answer
        await self.send(line)

    async def send(self, sentence: str) -> None:
        self.trace.mark_first("first_words")  # our own sentences come at once
        self.trace.mark_first("first_sentence")
        self.has_new_sentence.set()
        # Before any waiting, so an answer and a filler keep their order.
        self.voice.add(sentence)
        await self.page.show_sentence(sentence)

    async def say_error(self) -> None:
        """From the stored clip, because the voice service may be down."""
        self.is_remembered = False
        line = self.agent.lines["error"]
        clip = self.services.canned_audio.get_clip(line)
        if clip:
            await self.voice.play_error(line, clip)
