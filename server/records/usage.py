from dataclasses import asdict, dataclass


@dataclass
class Usage:
    """What a call has used, because we pay for all of it."""

    sent_audio_seconds: float = 0.0  # of the microphone, silence too
    input_tokens: int = 0
    output_tokens: int = 0
    web_searches: int = 0
    spoken_characters: int = 0  # stored clips are free
    wasted_drafts: int = 0  # if stopped very early, their tokens are missing above

    def take(self) -> dict:
        """The totals so far, and then every number starts at 0 again."""
        totals = asdict(self)
        for name in totals:
            setattr(self, name, 0)
        totals["sent_audio_seconds"] = round(totals["sent_audio_seconds"], 1)
        return totals
