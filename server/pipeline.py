import asyncio
from pathlib import Path

from server.errors import ServiceError, find_first_error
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

    async def run_turn(
        self, reply_id: int, question: str, silence_ms: float | None, page: Page
    ) -> Trace:
        trace = Trace(turn_id=reply_id)
        if silence_ms is not None:
            trace.include_silence(silence_ms)
        turn = Turn(reply_id, self.services, page, trace)
        status = "error"
        try:
            new_messages = await turn.run(question, self.messages)
            # Remembered only now, so a failed turn leaves nothing behind.
            self.messages += new_messages
            status = "done"
            return trace
        except asyncio.CancelledError:
            status = "stopped"  # the user interrupted, or left
            raise
        except ExceptionGroup as group:
            raise find_first_error(group) from None
        finally:
            trace.save(status, self.trace_file)


class Turn:
    def __init__(self, reply_id: int, services: Services, page: Page, trace: Trace):
        self.reply_id = reply_id
        self.services = services
        self.page = page
        self.trace = trace
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.answer: list[str] = []

    async def run(self, question: str, earlier_messages: list[dict]) -> list[dict]:
        await self.page.show_question(question)
        user_message = {"role": "user", "content": question}

        # If one task fails, the other one stops too.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.write([*earlier_messages, user_message]))
            tasks.create_task(self.speak())

        agent_message = {"role": "assistant", "content": " ".join(self.answer)}
        return [user_message, agent_message]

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
