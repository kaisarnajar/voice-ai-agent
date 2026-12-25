"""Runs a whole turn: the user's speech goes in, the agent's speech comes out."""

from dataclasses import dataclass
from pathlib import Path

from server.errors import ServiceError
from server.services import Services
from server.trace import TRACE_FILE, Trace

NOTHING_HEARD = "We did not hear anything. Please try again."


@dataclass
class Turn:
    """Everything that one finished turn produced."""

    question: str
    answer: str
    sound: bytes
    trace: Trace


class Conversation:
    """One user talking with the agent. It remembers what both of them said."""

    def __init__(self, services: Services, trace_file: Path = TRACE_FILE):
        self.services = services
        self.trace_file = trace_file
        self.messages: list[dict] = []
        self.turn_count = 0

    async def run_turn(self, audio: bytes) -> Turn:
        self.turn_count += 1
        trace = Trace(turn_id=self.turn_count)
        status = "error"  # until every step has worked
        try:
            turn = await self.run_steps(audio, trace)
            status = "done"
            return turn
        finally:
            # This also runs when a step fails, so failed turns are saved too.
            trace.save(status, self.trace_file)

    async def run_steps(self, audio: bytes, trace: Trace) -> Turn:
        """The three steps. Each one waits for the one before it."""
        if not audio:
            raise ServiceError(NOTHING_HEARD)
        question = await self.services.speech_to_text.transcribe(audio)
        trace.mark("stt_done")
        if not question:
            raise ServiceError(NOTHING_HEARD)

        user_message = {"role": "user", "content": question}
        answer = await self.services.language_model.reply(
            [*self.messages, user_message]
        )
        trace.mark("llm_done")

        sound = await self.services.text_to_speech.speak(answer)
        trace.mark("tts_done")

        # Remember the turn only now, so a failed turn leaves nothing behind.
        agent_message = {"role": "assistant", "content": answer}
        self.messages += [user_message, agent_message]
        return Turn(question, answer, sound, trace)
