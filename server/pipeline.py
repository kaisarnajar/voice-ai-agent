import asyncio
import math
from dataclasses import replace
from pathlib import Path

from server.conversation import ConversationMemory, make_message
from server.errors import ServiceError, find_first_error
from server.history import keep_heard
from server.llm import AnswerCutOff, LLMRequest, ToolRequest, ToolRound
from server.page import Page
from server.prompts import ANSWER_NOW
from server.sentences import SentenceSplitter
from server.services import Services
from server.tools.registry import ToolRegistry
from server.tools.runner import ToolRunner
from server.trace import TRACE_FILE, Trace
from server.tts import SpeechStream

APOLOGY = "Sorry, I don't have an answer to that. Could you ask it another way?"
NO_MORE_SENTENCES = None
MOST_TOOL_ROUNDS = 3  # for one question


class Conversation:
    def __init__(
        self,
        services: Services,
        tools: ToolRegistry,
        trace_file: Path = TRACE_FILE,
    ):
        self.services = services
        self.tool_runner = ToolRunner(tools)
        self.trace_file = trace_file
        self.memory = ConversationMemory(tools.get_all())
        self.turn: Turn | None = None  # the newest one

    async def run_turn(
        self, reply_id: int, question: str, silence_ms: float | None, page: Page
    ) -> Trace:
        trace = Trace(turn_id=reply_id)
        if silence_ms is not None:
            trace.include_silence(silence_ms)
        turn = Turn(reply_id, question, self.services, self.tool_runner, page, trace)
        self.turn = turn
        self.memory.start_turn()
        status = "error"
        try:
            await turn.run(self.memory.build_request(question))
            # Remembered only now, so a failed turn leaves nothing behind.
            self.memory.remember(
                question, " ".join(turn.get_final_sentences()), turn.tool_rounds
            )
            status = "done"
            return trace
        except asyncio.CancelledError:
            status = "stopped"  # the user interrupted, or left
            raise
        except ExceptionGroup as group:
            raise find_first_error(group) from None
        finally:
            trace.save(status, self.trace_file)

    def interrupt(self, reply_id: int, heard_seconds: float) -> None:
        turn = self.turn
        if turn is None or turn.reply_id != reply_id:  # that turn has not begun yet
            return
        answer = turn.get_heard_answer(heard_seconds)
        self.memory.remember(turn.question, answer, turn.tool_rounds)


class Turn:
    def __init__(
        self,
        reply_id: int,
        question: str,
        services: Services,
        tool_runner: ToolRunner,
        page: Page,
        trace: Trace,
    ):
        self.reply_id = reply_id
        self.question = question
        self.services = services
        self.tool_runner = tool_runner
        self.page = page
        self.trace = trace
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.answer: list[str] = []
        self.tool_rounds: list[ToolRound] = []
        self.final_start = 0  # where the sentences after the last tool begin
        self.sentence_ends: list[float] = []

    def is_asking(self, heard_seconds: float) -> bool:
        """Has the voice reached the last sentence, and is it a question?"""
        if not self.answer or len(self.sentence_ends) < len(self.answer):
            return False
        last_sentence_start = ([0.0] + self.sentence_ends)[-2]
        return self.answer[-1].endswith("?") and heard_seconds > last_sentence_start

    def get_text_between(self, start: float, end: float) -> str:
        """Every sentence that is spoken in this part of the sound."""
        sentences = []
        sentence_start = 0.0
        # A sentence that is still being made has no end yet.
        sentence_ends = [*self.sentence_ends, math.inf]
        for sentence, sentence_end in zip(self.answer, sentence_ends, strict=False):
            if sentence_start <= end and sentence_end >= start:
                sentences.append(sentence)
            sentence_start = sentence_end
        return " ".join(sentences)

    def get_final_sentences(self) -> list[str]:
        return self.answer[self.final_start :]

    def get_heard_answer(self, heard_seconds: float) -> str:
        """Without the sentences before a tool, because their round has them."""
        earlier_ends = self.sentence_ends[: self.final_start]
        start = earlier_ends[-1] if earlier_ends else 0.0
        ends = [end - start for end in self.sentence_ends[self.final_start :]]
        return keep_heard(self.get_final_sentences(), ends, heard_seconds - start)

    async def run(self, request: LLMRequest) -> None:
        await self.page.show_question(self.question)

        # If one task fails, the other one stops too.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.write(request))
            tasks.create_task(self.speak())

    async def write(self, request: LLMRequest) -> None:
        while tool_request := await self.write_sentences(request):
            tool_round = await self.run_tools(tool_request)
            self.tool_rounds.append(tool_round)
            self.final_start = len(self.answer)
            request = self.add_tool_round(request, tool_round)

        if not self.get_final_sentences():
            self.trace.mark_first("first_words")  # the model may have sent nothing
            await self.hand_over(APOLOGY)
        self.trace.mark("llm_done")
        await self.sentences.put(NO_MORE_SENTENCES)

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
            async for piece in self.services.language_model.stream_reply(request):
                if isinstance(piece, ToolRequest):
                    tool_request = piece
                    continue
                self.trace.mark_first("first_words")
                for sentence in splitter.add(piece):
                    await self.hand_over(sentence)
            last_sentence = splitter.finish()
        except AnswerCutOff:
            last_sentence = ""  # it stops in the middle, so we leave it out

        if last_sentence:
            await self.hand_over(last_sentence)
        return tool_request if request.can_use_tools else None

    async def run_tools(self, tool_request: ToolRequest) -> ToolRound:
        results = []
        for tool_call in tool_request.tool_calls:
            results.append(await self.tool_runner.run(tool_call))
        return ToolRound(tool_request, results)

    async def hand_over(self, sentence: str) -> None:
        self.trace.mark_first("first_sentence")
        self.answer.append(sentence)
        await self.page.show_sentence(sentence)
        await self.sentences.put(sentence)

    async def speak(self) -> None:
        # We connect while the first sentence is still being written.
        async with self.services.text_to_speech.open_stream() as stream:
            self.sentence_ends = stream.sentence_ends  # the stream fills this list
            first_sentence = await self.sentences.get()
            await stream.speak(first_sentence)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.send_other_sentences(stream))
                tasks.create_task(self.play_sound(stream))

    async def send_other_sentences(self, stream: SpeechStream) -> None:
        while (sentence := await self.sentences.get()) is not NO_MORE_SENTENCES:
            await stream.speak(sentence)
        await stream.finish()

    async def play_sound(self, stream: SpeechStream) -> None:
        has_sound = False
        async for piece in stream.listen():
            if not has_sound:
                has_sound = True
                self.trace.mark("first_audio")
                await self.page.start_sound(self.reply_id, self.trace.marks)
            await self.page.play(self.reply_id, piece)

        if not has_sound:
            raise ServiceError("Deepgram sent no sound.")
        self.trace.mark("tts_done")
