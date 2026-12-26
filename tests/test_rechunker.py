"""Tests for cutting sound into chunks of one size."""

import pytest

from server.audio import FRAME_BYTES, MIC_RATE, Rechunker, ms_to_bytes

# Every two bytes are a different number, so a lost or repeated part is noticed.
SOUND = b"".join(number.to_bytes(2, "little") for number in range(16_000))


def test_a_chunk_comes_as_soon_as_there_is_enough_sound():
    rechunker = Rechunker(chunk_bytes=4)
    assert rechunker.add(b"abc") == []
    assert rechunker.add(b"def") == [b"abcd"]
    assert rechunker.add(b"gh") == [b"efgh"]
    assert rechunker.add(b"") == []


def test_one_long_piece_gives_several_chunks():
    rechunker = Rechunker(chunk_bytes=4)
    assert rechunker.add(b"abcdefghij") == [b"abcd", b"efgh"]
    assert rechunker.waiting == b"ij"


@pytest.mark.parametrize("chunk_ms", [10, 20, 32, 80])
@pytest.mark.parametrize("piece_bytes", [FRAME_BYTES, 333, 5000])
def test_no_byte_is_lost_or_repeated(chunk_ms, piece_bytes):
    chunk_bytes = ms_to_bytes(chunk_ms, MIC_RATE)
    rechunker = Rechunker(chunk_bytes)

    chunks = []
    for start in range(0, len(SOUND), piece_bytes):
        chunks += rechunker.add(SOUND[start : start + piece_bytes])

    assert all(len(chunk) == chunk_bytes for chunk in chunks)
    assert len(rechunker.waiting) < chunk_bytes
    assert b"".join(chunks) + rechunker.waiting == SOUND
