"""The audio format we use everywhere: 16-bit PCM with one channel.

Sound is a list of numbers called samples. Each sample takes 2 bytes.
"""

MIC_RATE = 16_000  # samples per second from the microphone
TTS_RATE = 24_000  # samples per second in the agent's voice
BYTES_PER_SAMPLE = 2


def ms_to_samples(ms: int, rate: int) -> int:
    """How many samples are in this many milliseconds?"""
    return ms * rate // 1000


def ms_to_bytes(ms: int, rate: int) -> int:
    """How many bytes are in this many milliseconds?"""
    return ms_to_samples(ms, rate) * BYTES_PER_SAMPLE


def bytes_to_ms(size: int, rate: int) -> float:
    """How many milliseconds of sound are in this many bytes?"""
    samples = size / BYTES_PER_SAMPLE
    return samples / rate * 1000


# The browser sends the microphone sound in small pieces called frames.
FRAME_MS = 20
FRAME_SAMPLES = ms_to_samples(FRAME_MS, MIC_RATE)  # 320
FRAME_BYTES = ms_to_bytes(FRAME_MS, MIC_RATE)  # 640


class Rechunker:
    """Cuts sound into chunks of one size, whatever size the pieces have.

    The browser sends 20 ms, but a model may only accept 32 ms, for example.
    """

    def __init__(self, chunk_bytes: int):
        self.chunk_bytes = chunk_bytes
        self.waiting = b""  # too short for a chunk, so it waits for more sound

    def add(self, sound: bytes) -> list[bytes]:
        """Add the next piece. Returns every chunk that is now complete."""
        self.waiting += sound
        chunks = []
        while len(self.waiting) >= self.chunk_bytes:
            chunks.append(self.waiting[: self.chunk_bytes])
            self.waiting = self.waiting[self.chunk_bytes :]
        return chunks
