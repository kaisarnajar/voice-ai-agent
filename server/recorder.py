"""Keeps the user's speech from the moment they start talking until they finish."""

from server.audio import MIC_RATE, ms_to_bytes

MAX_RECORDING_MS = 60_000
MAX_RECORDING_BYTES = ms_to_bytes(MAX_RECORDING_MS, MIC_RATE)


class Recorder:
    def __init__(self):
        self.is_recording = False
        self.sound = bytearray()

    def start(self) -> None:
        self.is_recording = True
        self.sound = bytearray()

    def add(self, frame: bytes) -> None:
        """Keep this frame, unless nobody is talking or the recording is full."""
        is_full = len(self.sound) >= MAX_RECORDING_BYTES
        if self.is_recording and not is_full:
            self.sound += frame

    def finish(self) -> bytes:
        self.is_recording = False
        return bytes(self.sound)
