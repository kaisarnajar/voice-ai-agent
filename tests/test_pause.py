import pytest
from fastapi.testclient import TestClient
from voice import QUESTION, SILENCE

from benchmarks.simulate import QUESTION_FILE, read_sound, split_into_frames
from server.audio import FRAME_MS
from server.flux import FluxEvent, TurnChange
from server.main import app
from server.state import State

RECORDING = split_into_frames(read_sound(QUESTION_FILE))
PAUSE = {"type": "pause"}
RESUME = {"type": "resume"}


def cut_speech(ms):
    return RECORDING[: ms // FRAME_MS]


def make_silence(ms):
    return [SILENCE] * (ms // FRAME_MS)


def make_long_voice(ms):
    speech = cut_speech(2000)  # it has no long silence
    frames = speech * (ms // 2000 + 1)
    return frames[: ms // FRAME_MS]


async def hear(session, text, change=TurnChange.UPDATED):
    session.state = State.AGENT_TURN
    await session.follow_speech(FluxEvent(change, text))


async def talk_over(session, frames):
    for frame in frames:
        await session.pause_for_user(frame)


@pytest.fixture
def speaking_session(session):
    session.page.is_agent_speaking = True
    return session


@pytest.mark.asyncio
async def test_the_agent_pauses_while_the_user_talks(speaking_session, browser):
    await talk_over(speaking_session, cut_speech(200))
    assert browser.messages == []

    await talk_over(speaking_session, RECORDING[10:])
    assert browser.messages == [PAUSE]

    await talk_over(speaking_session, make_silence(1000))
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_a_short_silence_between_words_is_the_same_speech(
    speaking_session, browser
):
    okay = cut_speech(600) + make_silence(300) + cut_speech(600)
    await talk_over(speaking_session, okay + make_silence(1000))
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_each_new_speech_pauses_again(speaking_session, browser):
    speech = cut_speech(600) + make_silence(1000)
    await talk_over(speaking_session, speech + speech)
    assert browser.messages == [PAUSE, RESUME, PAUSE, RESUME]


@pytest.mark.asyncio
async def test_short_sounds_far_apart_do_not_add_up(speaking_session, browser):
    short_sound = cut_speech(200) + make_silence(1000)
    await talk_over(speaking_session, short_sound * 5)
    assert browser.messages == []


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["listening", "user_speaking", "thinking"])
async def test_there_is_no_pause_while_the_agent_is_silent(session, browser, state):
    await session.page.show_state(state)
    browser.messages.clear()
    await talk_over(session, RECORDING)
    assert browser.messages == []


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["", "Mm-hmm. Okay."])
async def test_long_noise_without_words_does_not_hold_the_agent(
    speaking_session, browser, text
):
    await talk_over(speaking_session, cut_speech(400))
    await hear(speaking_session, text)
    await talk_over(speaking_session, make_long_voice(2800))
    assert browser.messages == [PAUSE]

    await talk_over(speaking_session, make_long_voice(7000))
    assert browser.messages == [PAUSE, RESUME]

    await talk_over(speaking_session, make_silence(1000))
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_after_one_real_word_the_agent_waits_for_more(speaking_session, browser):
    await talk_over(speaking_session, cut_speech(600))
    await hear(speaking_session, "Yeah")
    await hear(speaking_session, "Yeah, write")
    await talk_over(speaking_session, make_silence(1000))
    assert browser.messages == [PAUSE]

    await hear(speaking_session, "Yeah, right.", TurnChange.ENDED)
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_one_real_word_does_not_hold_the_agent_forever(speaking_session, browser):
    await talk_over(speaking_session, cut_speech(600))
    await hear(speaking_session, "What")
    await talk_over(speaking_session, make_silence(4000))
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_after_a_clear_echo_a_voice_alone_does_not_pause(
    speaking_session, browser
):
    speaking_session.agent_text = "The moon orbits the Earth."
    speaking_session.find_agent_text = lambda: speaking_session.agent_text
    await talk_over(speaking_session, cut_speech(600))
    await hear(speaking_session, "The moon orbits")
    assert browser.messages == [PAUSE, RESUME]

    await talk_over(speaking_session, make_silence(1000) + cut_speech(600))
    assert browser.messages == [PAUSE, RESUME]


@pytest.mark.asyncio
async def test_a_new_answer_does_not_start_paused(speaking_session, browser):
    await talk_over(speaking_session, cut_speech(600))
    speaking_session.start_turn("Hello?")
    assert not speaking_session.is_paused
    await speaking_session.close()


def test_a_real_connection_pauses_and_resumes():
    with TestClient(app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "start"})
        send_frames(ws, QUESTION)
        read_until(ws, "turn_done")

        send_frames(ws, RECORDING + make_silence(1000))
        read_until(ws, "pause")
        read_until(ws, "resume")


def send_frames(ws, frames):
    for frame in frames:
        ws.send_bytes(frame)


def read_until(ws, message_type):
    while f'"type":"{message_type}"' not in ws.receive().get("text", ""):
        pass
