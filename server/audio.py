MIC_RATE = 16_000  # samples per second
TTS_RATE = 24_000  # samples per second
BYTES_PER_SAMPLE = 2  # 16-bit PCM


def ms_to_samples(ms: int, rate: int) -> int:
    return ms * rate // 1000


def ms_to_bytes(ms: int, rate: int) -> int:
    return ms_to_samples(ms, rate) * BYTES_PER_SAMPLE


def bytes_to_ms(size: int, rate: int) -> float:
    samples = size / BYTES_PER_SAMPLE
    return samples / rate * 1000


FRAME_MS = 20
FRAME_BYTES = ms_to_bytes(FRAME_MS, MIC_RATE)


class Rechunker:
    def __init__(self, chunk_bytes: int):
        self.chunk_bytes = chunk_bytes
        self.waiting = b""

    def add(self, sound: bytes) -> list[bytes]:
        self.waiting += sound
        chunks = []
        while len(self.waiting) >= self.chunk_bytes:
            chunks.append(self.waiting[: self.chunk_bytes])
            self.waiting = self.waiting[self.chunk_bytes :]
        return chunks
