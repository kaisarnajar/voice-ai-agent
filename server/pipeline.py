"""Runs a whole turn: the user's speech goes in, the agent's speech comes out."""

import asyncio
from pathlib import Path

from server.errors import ServiceError
from server.llm import AnswerCutOff
from server.page import Page
from server.sentences import SentenceSplitter
from server.services import Services
from server.speech import LiveSpeech
from server.stt import TranscriptStream
from server.trace import TRACE_FILE, Trace
from server.transcript import QuestionText
from server.tts import SpeechStream

NOTHING_HEARD = "We did not hear anything. Please try again."
APOLOGY = "Sorry, I don't have an answer to that. Could you ask it another way?"
NO_MORE_SENTENCES = None  # the last thing in the queue


class Conversation:
    """One user talking with the agent. It remembers what both of them said."""

    def __init__(self, services: Services, trace_file: Path = TRACE_FILE):
        self.services = services
        self.trace_file = trace_file
        self.messages: list[dict] = []
        self.turn_count = 0

    async def run_turn(self, speech: LiveSpeech, page: Page) -> Trace:
        """Starts when the user starts to talk, and ends after the answer."""
        self.turn_count += 1
        trace = Trace(turn_id=self.turn_count)
        turn = Turn(self.services, page, trace)
        status = "error"  # until every step has worked
        try:
            new_messages = await turn.run(speech, self.messages)
            # Remember the turn only now, so a failed turn leaves nothing behind.
            self.messages += new_messages
            status = "done"
            return trace
        except asyncio.CancelledError:
            status = "stopped"  # the user interrupted, or left
            raise
        except ExceptionGroup as group:
            raise find_first_error(group) from None
        finally:
            # This also runs when a step fails, so failed turns are saved too.
            trace.save(status, self.trace_file)


class Turn:
    """One question and its answer. The agent speaks while it is still writing."""

    def __init__(self, services: Services, page: Page, trace: Trace):
        self.services = services
        self.page = page
        self.trace = trace
        # The writer puts sentences in, and the speaker takes them out.
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.answer: list[str] = []  # every sentence so far

    async def run(self, speech: LiveSpeech, earlier_messages: list[dict]) -> list[dict]:
        """Returns what the user and the agent said."""
        question = await self.understand(speech)
        # The caller's wait begins when they stop talking.
        await speech.finished.wait()
        self.trace.started_at = speech.finished_at
        self.trace.mark("stt_done")
        if not question:
            raise ServiceError(NOTHING_HEARD)

        await self.page.show_question(question)
        user_message = {"role": "user", "content": question}

        # Both run at the same time. If one fails, the other one stops too.
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(self.write([*earlier_messages, user_message]))
            tasks.create_task(self.speak())

        agent_message = {"role": "assistant", "content": " ".join(self.answer)}
        return [user_message, agent_message]

    async def understand(self, speech: LiveSpeech) -> str:
        """Turn the speech into text while the user is still talking."""
        question = QuestionText()
        async with (
            self.services.speech_to_text.open_stream() as stream,
            asyncio.TaskGroup() as tasks,
        ):
            tasks.create_task(self.send_speech(speech, stream))
            async for transcript in stream.listen():
                question.add(transcript)
                await self.page.show_live_text(question.sure, question.guess)
        return question.read()

    async def send_speech(self, speech: LiveSpeech, stream: TranscriptStream) -> None:
        async for frame in speech.read():
            await stream.send_audio(frame)
        await stream.finish()

    async def write(self, messages: list[dict]) -> None:
        """Write the answer, and hand over each sentence when it is complete."""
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
        """Turn the sentences into sound."""
        # We connect while the first sentence is still being written.
        async with self.services.text_to_speech.open_stream() as stream:
            first_sentence = await self.sentences.get()
            await stream.speak(first_sentence)
            # Send the other sentences, and play the sound at the same time.
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.send_other_sentences(stream))
                tasks.create_task(self.play_sound(stream))

    async def send_other_sentences(self, stream: SpeechStream) -> None:
        while (sentence := await self.sentences.get()) is not NO_MORE_SENTENCES:
            await stream.speak(sentence)
        await stream.finish()

    async def play_sound(self, stream: SpeechStream) -> None:
        """Send each piece of sound to the page as soon as it arrives."""
        has_sound = False
        async for piece in stream.listen():
            if not has_sound:
                has_sound = True
                self.trace.mark("first_audio")
                await self.page.start_sound(self.trace.marks)
            await self.page.play(piece)

        if not has_sound:
            raise ServiceError("Deepgram sent no sound.")
        self.trace.mark("tts_done")


def find_first_error(group: ExceptionGroup) -> Exception:
    """Tasks that run together put their errors in a group. Take the first one out."""
    error = group.exceptions[0]
    if isinstance(error, ExceptionGroup):  # a group inside a group
        return find_first_error(error)
    return error
