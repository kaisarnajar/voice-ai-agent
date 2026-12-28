import asyncio

from server.audio import TTS_BYTES_PER_SECOND
from server.call.page import Page
from server.errors import ServiceError
from server.records.trace import Trace
from server.services import Services
from server.speaking.speech_text import make_speakable
from server.speaking.spoken_answer import SpokenAnswer, estimate_ends
from server.speaking.tts import SpeechStream

NO_MORE_SENTENCES = None


class AnswerVoice:
    """Reads one answer aloud while it is still being written."""

    def __init__(
        self,
        reply_id: int,
        answer: SpokenAnswer,
        services: Services,
        page: Page,
        trace: Trace,
    ):
        self.reply_id = reply_id
        self.answer = answer
        self.services = services
        self.page = page
        self.trace = trace
        self.sentences: asyncio.Queue[str | None] = asyncio.Queue()
        self.timed_start = 0  # the answer that starts here has its time already

    def add(self, sentence: str) -> None:
        self.sentences.put_nowait(make_speakable(sentence, self.services.speech_rules))

    def add_end(self) -> None:
        self.sentences.put_nowait(NO_MORE_SENTENCES)

    async def speak(self) -> None:
        # We connect while the first sentence is still being written.
        async with self.services.text_to_speech.open_stream() as stream:
            self.answer.sentence_ends = stream.sentence_ends  # the stream fills it
            first_sentence = await self.sentences.get()
            await self.speak_sentence(stream, first_sentence)
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(self.speak_other_sentences(stream))
                tasks.create_task(self.play_sound(stream))

    async def speak_other_sentences(self, stream: SpeechStream) -> None:
        while (sentence := await self.sentences.get()) is not NO_MORE_SENTENCES:
            await self.speak_sentence(stream, sentence)
        await stream.finish()

    async def speak_sentence(self, stream: SpeechStream, sentence: str) -> None:
        self.services.usage.spoken_characters += len(sentence)
        await stream.speak(sentence)

    async def play_sound(self, stream: SpeechStream) -> None:
        has_sound = False
        async for piece in stream.listen():
            if not has_sound:
                has_sound = True
                self.trace.mark("first_audio")
                await self.page.start_sound(self.reply_id, self.trace.marks)
            await self.time_answer()
            await self.page.play(self.reply_id, piece)

        if not has_sound:
            raise ServiceError("Deepgram sent no sound.")
        self.trace.mark("tts_done")

    async def time_answer(self) -> None:
        """Only for an answer that comes after a filler or another sentence."""
        start = self.answer.final_start
        if start != self.timed_start and self.answer.is_sounding():
            self.timed_start = start
            # The browser may still be playing the sentence before it.
            self.trace.mark("answer_audio", self.page.read_seconds_left())
            await self.page.start_answer(self.trace.marks)

    async def play_clip(self, clip: bytes) -> None:
        """A stored clip has the whole answer in it."""
        seconds = len(clip) / TTS_BYTES_PER_SECOND
        self.answer.sentence_ends = estimate_ends(self.answer.sentences, seconds)
        self.trace.mark("first_audio")
        await self.page.start_sound(self.reply_id, self.trace.marks)
        await self.page.play(self.reply_id, clip)
        self.trace.mark("tts_done")

    async def play_error(self, line: str, clip: bytes) -> None:
        """Maybe in the middle of an answer that has failed."""
        if not self.page.is_agent_speaking:
            for name in ("first_words", "first_sentence", "first_audio"):
                self.trace.mark_first(name)  # the page shows all of them
            await self.page.start_sound(self.reply_id, self.trace.marks)
        clock = self.page.playback_clock
        line_start = clock.sound_seconds
        await self.page.play(self.reply_id, clip)
        self.answer.end_with(line, line_start, clock.sound_seconds)
