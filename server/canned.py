import hashlib
import json
import os
from pathlib import Path

from server.audio import BYTES_PER_SAMPLE, TTS_BYTES_PER_SECOND
from server.errors import ServiceError
from server.log import logger
from server.tts import DeepgramTextToSpeech

CLIP_FOLDER = Path("clips")
LINES = {
    "greeting": "Hi there! I can check the weather, search the web, and set timers"
    " for you. What would you like to know?",
}


class CannedAudio:
    """Lines that never change are made once and kept on disk."""

    def __init__(
        self, text_to_speech: DeepgramTextToSpeech, folder: Path = CLIP_FOLDER
    ):
        self.text_to_speech = text_to_speech
        self.folder = folder

    def get_clip(self, name: str) -> bytes | None:
        try:
            clip = self.get_path(name).read_bytes()
        except OSError:
            return None
        return clip if is_complete(clip) else None

    async def make_missing_clips(self) -> None:
        for name in LINES:
            if self.get_clip(name) is None:
                await self.make_clip(name)

    async def make_clip(self, name: str) -> None:
        try:
            clip = await self.speak(LINES[name])
            self.save(name, clip)
            seconds = len(clip) / TTS_BYTES_PER_SECOND
            logger.info("Made the clip %s: %.1f seconds", name, seconds)
        except (ServiceError, OSError) as error:
            logger.warning("Cannot make the clip %s: %s", name, error)
        except Exception:  # our own mistake, but the server works without it
            logger.exception("Cannot make the clip %s", name)

    async def speak(self, text: str) -> bytes:
        async with self.text_to_speech.open_stream() as stream:
            await stream.speak(text)
            await stream.finish()
            clip = b"".join([piece async for piece in stream.listen()])
        if not is_complete(clip):
            raise ServiceError("Deepgram sent no complete sound.")
        return clip

    def save(self, name: str, clip: bytes) -> None:
        self.folder.mkdir(exist_ok=True)
        path = self.get_path(name)
        unfinished = path.with_suffix(f".{os.getpid()}")
        unfinished.write_bytes(clip)
        unfinished.replace(path)  # so nobody sees half of a clip

    def get_path(self, name: str) -> Path:
        sound = json.dumps([LINES[name], self.text_to_speech.sound_settings])
        return self.folder / f"{hashlib.sha256(sound.encode()).hexdigest()}.pcm"


def is_complete(clip: bytes) -> bool:
    return len(clip) > 0 and len(clip) % BYTES_PER_SAMPLE == 0
