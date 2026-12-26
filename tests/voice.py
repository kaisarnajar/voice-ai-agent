# The stand-in for Flux takes any sound for a voice, and zeros for silence.
VOICE = b"\1" * 640
SILENCE = bytes(640)

START_TALKING = [VOICE] * 5
QUESTION = [*START_TALKING, SILENCE]
