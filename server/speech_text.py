import re

SHARP = re.compile(r"\b([A-G])#(?!\w)")  # as in "C#" or "F# minor"


def make_speakable(text: str) -> str:
    """Only for the voice. The page and the memory keep the written text."""
    return SHARP.sub(r"\1 sharp", text)
