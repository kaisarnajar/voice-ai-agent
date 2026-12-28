import asyncio
import math
from dataclasses import dataclass

from fastapi import WebSocket, WebSocketDisconnect

from server.audio import FRAME_MS
from server.call.conversation import Conversation
from server.call.end_reason import EndReason
from server.call.idle import IdleClock
from server.call.page import Page
from server.call.state import Action, Event, State, get_next
from server.call.time_limit import TimeLimit
from server.errors import OUR_MISTAKE, ServiceError
from server.hearing.flux import FluxEvent, TurnChange
from server.hearing.hold import is_hold_request
from server.hearing.listener import Listener
from server.hearing.talk_over import TalkOver
from server.hearing.vad import SilenceStopwatch
from server.log import logger
from server.records.calls import CallLog
from server.records.trace import Trace
from server.records.trace_log import TraceLog
from server.services import Services
from server.tools.timers import Timers
from server.tools.toolbox import create_tools

LONGEST_WAIT_FOR_BROWSER = 0.5  # seconds
LONGEST_WAIT_AFTER_GOODBYE = 5.0  # seconds, the user may pause it for 3
TIME_FOR_LAST_WORDS = 1.0  # seconds, a voice is noticed a moment late
LONGEST_SOUND_DELAY = 5.0  # seconds, anything longer is a mistake
LONGEST_WARM_UP = 5.0  # seconds


@dataclass
class ReceivedAudio:
    frames: int = 0
    bytes: int = 0

    def add(self, frame: bytes) -> None:
        self.frames += 1
        self.bytes += len(frame)


class Session:
    def __init__(self, ws: WebSocket, services: Services):
        services = services.for_one_call()
        self.usage = services.usage
        self.lines = services.agent.lines
        self.page = Page(ws)
        self.timers = Timers(on_end=self.announce)
        tools = create_tools(services, self.timers, self.start_ending)
        self.conversation = Conversation(services, tools)
        self.drafts = self.conversation.drafts
        self.language_model = services.language_model
        self.warm_up_task: asyncio.Task | None = None
        self.trace_log = TraceLog()
        self.call_log = CallLog(self.trace_log.call_id, self.usage, services.limits)
        self.has_greeted = False
        # Only while the newest reply is a goodbye.
        self.ending_reason: EndReason | None = None
        self.goodbye_was_played = asyncio.Event()
        self.announcements: list[str] = []  # they wait until nobody talks
        self.received = ReceivedAudio()
        self.listener = Listener(
            services.speech_to_text,
            on_event=self.follow_speech,
            on_break=self.drop_question,
            on_problem=self.show_hearing_problem,
        )
        self.stopwatch = SilenceStopwatch()
        self.idle_clock = IdleClock(self.say_idle_line, self.lines)
        self.time_limit = TimeLimit(
            self.make_next_announcement, self.end_call, lines=self.lines
        )
        self.is_muted = False
        self.talk_over = TalkOver(self.page, self.conversation)
        self.state = State.LISTENING
        self.user_lock = asyncio.Lock()  # for speech and typed text at the same time
        self.is_speech_replaced = False  # the user typed before the sentence ended
        self.word_confidence: list[float | None] = []  # of the newest question
        self.reply_id = 0  # the newest reply
        self.heard_seconds: asyncio.Future[float] | None = None  # while we wait for it
        # An interrupted turn stays here until it has really stopped.
        self.turn_tasks: set[asyncio.Task] = set()

    @property
    def is_ending(self) -> bool:
        return self.ending_reason is not None

    def start(self) -> None:
        self.call_log.start()
        self.is_muted = False
        self.talk_over.start_call()
        self.listener.start()
        self.time_limit.start()
        self.start_idle_clock()
        if self.warm_up_task is None or self.warm_up_task.done():
            self.warm_up_task = asyncio.create_task(self.warm_up())

    async def greet(self) -> None:
        if not self.has_greeted:  # only once in a call, not after every Stop
            self.has_greeted = True
            await self.announce(self.lines["greeting"])

    def start_idle_clock(self) -> None:
        is_silent_on_purpose = self.is_muted or self.timers.timers
        is_waiting = self.state is State.LISTENING and not is_silent_on_purpose
        if is_waiting and self.listener.is_running():
            self.idle_clock.start()

    async def say_idle_line(self, text: str) -> None:
        await self.handle(Event.ANNOUNCEMENT, text)

    async def warm_up(self) -> None:
        try:
            async with asyncio.timeout(LONGEST_WARM_UP):
                await self.language_model.warm_up()
        except (ServiceError, TimeoutError) as error:
            logger.warning("The warm-up failed: %r", error)
        except Exception:  # our own mistake, but the call works without it
            logger.exception("The warm-up failed")

    def add_audio(self, frame: bytes) -> None:
        self.received.add(frame)
        if self.listener.is_running():
            self.usage.sent_audio_seconds += FRAME_MS / 1000
        self.listener.add(frame)
        self.stopwatch.add(frame)

    async def follow_speech(self, event: FluxEvent) -> None:
        async with self.user_lock:
            if event.change is TurnChange.STARTED:
                self.is_speech_replaced = False
            if not self.is_speech_replaced:
                await self.follow_event(event)

    async def follow_event(self, event: FluxEvent) -> None:
        if event.change is TurnChange.STARTED:
            self.talk_over.start_speech(self.state is State.AGENT_TURN, self.is_ending)
        if self.state is not State.USER_SPEAKING:
            self.talk_over.update_agent_text()
        if self.talk_over.get_user_text(event.text):
            self.idle_clock.hear_user()
        is_agents_turn = self.state is State.AGENT_TURN
        if is_agents_turn and await self.talk_over.is_interruption(event):
            await self.handle(Event.INTERRUPTED)
        if event.change is TurnChange.STARTED:
            await self.handle(Event.SPEECH_STARTED)
        if self.state is State.USER_SPEAKING:
            await self.page.show_live_text(event.text)
        self.update_draft(event)
        if event.change is TurnChange.ENDED:
            self.word_confidence = event.word_confidence
            await self.finish_speech(event.text)

    def set_muted(self, is_muted: bool) -> None:
        self.is_muted = is_muted
        self.idle_clock.stop()
        self.idle_clock.hear_user()
        self.start_idle_clock()

    def wait_for_typing(self) -> None:
        """Every key gives the user more time before the check-in."""
        self.idle_clock.hold()
        self.start_idle_clock()

    async def answer_typed_text(self, text: str, heard_seconds: float) -> None:
        """The page has stopped the agent's voice already."""
        self.receive_heard_seconds(self.reply_id, heard_seconds)
        async with self.user_lock:
            if self.call_log.start_time is None:  # no call is running
                return
            self.is_speech_replaced = self.listener.is_in_turn
            self.listener.forget_turn()
            self.stopwatch.reset()  # the wait begins now, and not after a sound
            self.word_confidence = []
            self.drafts.drop()
            self.idle_clock.reset()
            self.talk_over.start_typed_text()
            await self.handle(Event.INTERRUPTED, heard_seconds=heard_seconds)
            await self.handle(Event.SPEECH_STARTED)
            await self.finish_speech(text.strip())

    def update_draft(self, event: FluxEvent) -> None:
        if event.change in (TurnChange.STARTED, TurnChange.RESUMED):
            self.drafts.drop()
        if event.change is not TurnChange.PROBABLY_ENDED:
            return
        is_users_turn = self.state is State.USER_SPEAKING
        if not is_users_turn or self.is_hold_request(event.text):
            return
        if self.talk_over.needs_answer(event.text):
            self.conversation.draft_answer(event.text)

    async def finish_speech(self, question: str) -> None:
        self.call_log.add_user_text(self.talk_over.get_user_text(question))
        question_to_repeat = self.conversation.get_question_to_repeat(question)
        if self.is_hold_request(question):
            self.drafts.drop()
            self.idle_clock.is_on_hold = True
            await self.handle(Event.ANNOUNCEMENT, self.lines["take_your_time"])
        elif not self.talk_over.needs_answer(question):
            await self.handle(Event.NOTHING_TO_ANSWER)
        elif question_to_repeat:
            await self.handle(Event.ANNOUNCEMENT, question_to_repeat)
        else:
            self.idle_clock.reset()
            await self.handle(Event.SPEECH_ENDED, question)

    def is_hold_request(self, text: str) -> bool:
        return is_hold_request(self.talk_over.get_user_text(text))

    async def drop_question(self) -> None:
        await self.handle(Event.HEARING_LOST)

    async def show_hearing_problem(self, message: str) -> None:
        self.idle_clock.stop()  # we could not hear an answer
        await self.page.show_problem(f"{message} Press Stop, and then Start.")

    async def finish_playback(self, reply_id: int) -> None:
        if reply_id != self.reply_id:
            return
        if self.is_ending:  # finish_goodbye does the rest
            self.goodbye_was_played.set()
        else:
            await self.end_reply()

    async def end_reply(self) -> None:
        self.trace_log.end_turn(self.reply_id, "done")
        self.record_reply(heard_seconds=math.inf)
        self.talk_over.end_reply()
        if self.listener.is_in_turn:
            await self.handle(Event.PLAYBACK_DONE_WHILE_USER_SPEAKS)
        else:
            await self.handle(Event.PLAYBACK_DONE)

    def note_sound_start(self, reply_id: int, seconds_from_now: float) -> None:
        if 0 <= seconds_from_now <= LONGEST_SOUND_DELAY:
            self.trace_log.mark_browser_audio(reply_id, seconds_from_now)

    async def announce(self, text: str) -> None:
        self.announcements.append(text)
        await self.make_next_announcement()

    async def make_next_announcement(self) -> None:
        if self.state is not State.LISTENING:
            return
        line = self.time_limit.take_line()
        if not line and self.announcements:
            line = self.announcements.pop(0)
        if line:
            await self.handle(Event.ANNOUNCEMENT, line)

    async def handle(
        self, event: Event, text: str = "", heard_seconds: float | None = None
    ) -> None:
        self.state, action = get_next(self.state, event)
        if self.state is not State.LISTENING:
            self.idle_clock.stop()
        if self.state is State.USER_SPEAKING:
            self.ending_reason = None
        match action:
            case Action.FOLLOW_USER:
                await self.page.show_state("user_speaking")
            case Action.INTERRUPT_AGENT:
                await self.interrupt(heard_seconds)
                await self.page.show_state("user_speaking")
            case Action.START_TURN:
                self.start_turn(question=text)
                await self.page.show_state("thinking")
            case Action.ANNOUNCE:
                self.start_turn(announcement=text)
                await self.page.show_state("thinking")
            case Action.LISTEN_AGAIN:
                await self.listen_again()

    async def listen_again(self) -> None:
        self.stopwatch.reset()
        self.drafts.drop()
        # What Flux heard during the agent's turn is not a new question.
        self.listener.forget_turn()
        if self.is_ending:
            await self.end_call()
            return
        await self.page.show_state("listening")
        await self.make_next_announcement()
        self.start_idle_clock()

    def start_ending(self, reason: str) -> None:
        self.ending_reason = EndReason(reason)

    async def end_call(self) -> None:
        # A yes in the next call must not approve it.
        self.conversation.tool_runner.forget_waiting_call()
        reason = self.ending_reason or EndReason.MAX_DURATION
        await self.page.show_call_end(reason)
        await self.stop(self.estimate_heard_seconds(), reason)

    async def stop(
        self, heard_seconds: float, reason: EndReason = EndReason.USER_PRESSED_STOP
    ) -> None:
        self.listener.stop()
        self.time_limit.stop()
        self.idle_clock.stop()
        self.idle_clock.reset()  # it was the user who pressed Stop
        self.stop_turn()
        self.trace_log.end_turn(self.reply_id, "stopped", heard_seconds)
        if self.state is State.AGENT_TURN:
            self.conversation.interrupt(self.reply_id, heard_seconds)
        self.finish_call_log(heard_seconds, reason)
        self.stopwatch.reset()
        self.ending_reason = None
        self.state = State.LISTENING
        await self.page.show_state("listening")
        await self.make_next_announcement()

    def start_turn(self, question: str = "", announcement: str = "") -> None:
        self.reply_id += 1
        self.ending_reason = None
        if announcement == self.lines["goodbye"]:
            is_over = self.time_limit.is_over()
            self.ending_reason = (
                EndReason.MAX_DURATION if is_over else EndReason.SILENCE
            )
        self.goodbye_was_played.clear()
        trace = Trace(turn_id=self.reply_id)
        self.talk_over.start_reply(trace)
        if question:
            trace.word_confidence = self.word_confidence
        silence_ms = self.stopwatch.read_ms()
        if question and silence_ms is not None:
            trace.include_silence(silence_ms)
        self.trace_log.start_turn(trace)
        task = asyncio.create_task(self.run_turn(question, announcement, trace))
        self.turn_tasks.add(task)
        task.add_done_callback(self.turn_tasks.discard)

    def stop_turn(self) -> None:
        self.drafts.drop()
        for task in self.turn_tasks - {asyncio.current_task()}:
            if not task.cancelling():  # it may be closing its connections already
                task.cancel()

    async def interrupt(self, known_seconds: float | None = None) -> None:
        self.stop_turn()
        trace = self.trace_log.take_trace(self.reply_id)
        heard_seconds = self.estimate_heard_seconds()
        try:
            if self.page.is_agent_speaking:
                if known_seconds is None:
                    known_seconds = await self.ask_heard_seconds()
                heard_seconds = known_seconds
        finally:  # a Stop or a closed page may end the wait
            if trace:
                self.trace_log.save(trace, "interrupted", heard_seconds)
            self.record_reply(heard_seconds)
        if self.talk_over.is_over_question:
            heard_seconds = math.inf  # an answer makes no sense without its question
        self.conversation.interrupt(self.reply_id, heard_seconds)

    def finish_call_log(self, heard_seconds: float, reason: EndReason) -> None:
        is_interrupting = self.heard_seconds is not None
        if self.state is State.AGENT_TURN or is_interrupting:
            self.record_reply(heard_seconds)
        self.call_log.finish(self.ending_reason or reason)

    def record_reply(self, heard_seconds: float) -> None:
        turn = self.conversation.turn
        if turn and turn.reply_id == self.reply_id:  # otherwise it has not begun yet
            self.call_log.add_reply(turn, heard_seconds)

    def estimate_heard_seconds(self) -> float:
        if self.page.is_agent_speaking:
            return self.page.playback_clock.read()
        return 0.0

    async def ask_heard_seconds(self) -> float:
        estimate = self.page.playback_clock.read()
        self.heard_seconds = asyncio.Future()
        await self.page.stop_playback(self.reply_id)
        try:
            return await asyncio.wait_for(self.heard_seconds, LONGEST_WAIT_FOR_BROWSER)
        except TimeoutError:
            logger.warning("The browser did not say how much was heard")
            return estimate
        finally:
            self.heard_seconds = None

    def receive_heard_seconds(self, reply_id: int, heard_seconds: float) -> None:
        is_expected = self.heard_seconds and not self.heard_seconds.done()
        if is_expected and reply_id == self.reply_id:
            self.heard_seconds.set_result(heard_seconds)

    async def close(self) -> None:
        self.timers.close()
        self.listener.stop()
        self.time_limit.stop()
        self.stop_turn()
        heard_seconds = self.estimate_heard_seconds()
        self.trace_log.end_turn(self.reply_id, "stopped", heard_seconds)
        self.finish_call_log(heard_seconds, EndReason.USER_HUNG_UP)

        # Everything is saved before the first wait, because it may never end.
        await self.idle_clock.close()
        if self.warm_up_task:
            self.warm_up_task.cancel()
            await asyncio.wait([self.warm_up_task])
        await self.listener.close()
        await self.time_limit.close()
        if self.turn_tasks:
            await asyncio.wait(self.turn_tasks)
        await self.drafts.close()
        await self.conversation.tool_runner.close()
        await self.conversation.compaction.close()
        await self.trace_log.close()
        await self.call_log.close()

    async def run_turn(self, question: str, announcement: str, trace: Trace) -> None:
        try:
            if announcement:
                await self.conversation.announce(announcement, self.page, trace)
            else:
                await self.conversation.run_turn(question, self.page, trace)
            await self.finish_turn(trace)
        except WebSocketDisconnect:
            pass  # the browser left while we were sending
        except ServiceError as error:
            logger.warning("Turn failed: %s", error)
            await self.show_turn_problem(trace, str(error))
        except Exception:  # our own mistake, so the user gets no details
            logger.exception("Turn failed")
            await self.show_turn_problem(trace, OUR_MISTAKE)

    async def finish_turn(self, trace: Trace) -> None:
        needs_yes = self.conversation.needs_yes()
        await self.page.finish(trace.turn_id, trace.marks, needs_yes)
        if self.is_ending:
            await self.finish_goodbye()

    async def finish_goodbye(self) -> None:
        """An interruption cancels this, and then the call stays open."""
        seconds_left = self.page.read_seconds_left()
        try:
            async with asyncio.timeout(seconds_left + LONGEST_WAIT_AFTER_GOODBYE):
                await self.goodbye_was_played.wait()
                await asyncio.sleep(TIME_FOR_LAST_WORDS)
                while self.listener.is_in_turn or self.talk_over.is_paused:
                    await asyncio.sleep(0.1)  # until we know the words
        except TimeoutError:
            logger.warning("The goodbye took too long")
        await self.end_reply()

    async def show_turn_problem(self, trace: Trace, message: str) -> None:
        self.trace_log.end_turn(trace.turn_id, "failed")
        await self.page.show_problem(message)
        is_newest = trace.turn_id == self.reply_id
        if not is_newest or self.state is not State.AGENT_TURN:
            return  # the user has interrupted or stopped it
        try:
            if not self.is_ending:  # its "try again" does not fit a goodbye
                await self.conversation.turn.say_error()
            if self.page.is_agent_speaking:  # the browser says when it is done
                await self.finish_turn(trace)
                return
        except WebSocketDisconnect:
            return  # the browser left while we were sending
        except Exception:
            logger.exception("Cannot say the error line")
        await self.handle(Event.TURN_FAILED)
