"""Audio formats used everywhere: 16-bit PCM, one channel."""

MIC_RATE = 16_000  # samples per second, browser to server
TTS_RATE = 24_000  # samples per second, server to browser
BYTES_PER_SAMPLE = 2  # 16 bits
FRAME_MS = 20  # length of one microphone frame


def ms_to_samples(ms: int, rate: int) -> int:
    return ms * rate // 1000


def ms_to_bytes(ms: int, rate: int) -> int:
    return ms_to_samples(ms, rate) * BYTES_PER_SAMPLE


def bytes_to_ms(size: int, rate: int) -> float:
    return size * 1000 / (rate * BYTES_PER_SAMPLE)


FRAME_SAMPLES = ms_to_samples(FRAME_MS, MIC_RATE)  # 320
FRAME_BYTES = ms_to_bytes(FRAME_MS, MIC_RATE)  # 640
