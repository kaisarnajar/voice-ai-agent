from enum import StrEnum


class EndReason(StrEnum):
    """Why a call ended. The page knows some of these names too."""

    USER_SAID_GOODBYE = "user_said_goodbye"
    TASK_DONE = "task_done"
    ABUSIVE = "abusive"
    SILENCE = "silence"
    MAX_DURATION = "max_duration"
    USER_PRESSED_STOP = "user_pressed_stop"
    USER_HUNG_UP = "user_hung_up"  # the page was closed or lost
