import asyncio
import math
from pathlib import Path

from server.errors import ServiceError, find_first_error
from server.history import keep_heard
from server.llm import AnswerCutOff
from server.page import Page
from server.sentences import SentenceSplitter
from server.services import Services
from server.trace import TRACE_FILE, Trace
from server.tts import SpeechStream

APOLOGY = "Sorry, I don't have an answer to that. Could you ask it another way?"
NO_MORE_SENTENCES = None


class Conversation:
    def __init__(self, services: Services, trace_file: Path = TRACE_FILE):
        self.services = services
        self.trace_file = trace_file
        self.messages: list[dict] = []
        self.earlier_messages: list[dict] = []  # before the newest turn
        self.turn: Turn | None = None  # the newest one

    async def run_turn(
        self, reply_id: int, question: str, silence_ms: float | None, page: Page
    ) -> Trace:
        trace = Trace(turn_id=reply_id)
        if silence_ms is not None:
            trace.include_silence(silence_ms)
        turn = Turn(reply_id, question, self.services, page, trace)
        self.turn = turn
        self.earlier_messages = self.messages
        status = "error"
        try:
            await turn.run(self.earlier_messages)
            # Remembered only now, so a failed turn leaves nothing behind.
            self.remember(turn, " ".join(turn.answer))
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
        answer = keep_heard(turn.answer, turn.sentence_ends, heard_seconds)
        self.remember(turn, answer)

    def remember(self, turn: "Turn", answer: str) -> None:
        self.messages = [
            *self.earlier_messages,
            turn.user_message,
            {"role": "assistant", "content": answer},
        ]


class Turn:
    def __init__(
        self,
        reply_id: int,
        question: str,
        services: Services,
        page: Page,
        trace: Trace,
    ):
        self.reply_id = reply_id
        self.question = question
        self.user_message = {"role": "user", "content": question}
        self.services = services
        self.page = page
        self.trace = trace
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.answer: list[str] = []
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

    async def run(self, earlier_messages: list[dict]) -> None:
        await self.page.show_question(self.question)

        # If one task fails, the other one stops too.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.write([*earlier_messages, self.user_message]))
            tasks.create_task(self.speak())

    async def write(self, messages: list[dict]) -> None:
        splitter = SentenceSplitter()
        try:
            async for piece in self.services.language_model.stream_reply(messages):
                self.trace.mark_first("first_words")
                for sentence in splitter.add(piece):
                    await self.hand_over(sentence)
            last_sentence = splitter.finish()
        except AnswerCutOff:
            last_sentence = ""  # it stops in the middle, so we leave it out

        if last_sentence:
            await self.hand_over(last_sentence)
        if not self.answer:
            self.trace.mark_first("first_words")  # Claude may have sent nothing
            await self.hand_over(APOLOGY)
        self.trace.mark("llm_done")
        await self.sentences.put(NO_MORE_SENTENCES)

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
