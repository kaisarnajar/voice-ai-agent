from benchmarks.simulate import QUESTION_FILE, read_sound, split_into_frames

QUESTION = split_into_frames(read_sound(QUESTION_FILE))
SILENCE = [bytes(640)] * 50  # one second
