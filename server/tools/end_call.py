from collections.abc import Callable

from server.call.end_reason import EndReason
from server.tools.registry import Tool

REASONS = [EndReason.USER_SAID_GOODBYE, EndReason.TASK_DONE, EndReason.ABUSIVE]
STATUS = "The call ends after your goodbye, unless the user goes on talking."


def create_end_call_tool(on_end: Callable[[str], None]) -> Tool:
    async def end_call(reason: str) -> dict:
        on_end(reason)
        return {"status": STATUS}

    return Tool(
        name="end_call",
        description=(
            "End the call. Use it only if everything the user asked for is done, and "
            "they clearly said goodbye or that they need nothing more. Also use it if "
            "the user is still abusive after your warning. Never use it if they ask "
            'for something else, as in "Thanks, and another thing". Say one short '
            "goodbye in the same reply, before you use it."
        ),
        inputs={
            "reason": {"type": "string", "enum": [str(reason) for reason in REASONS]}
        },
        run=end_call,
        ends_call=True,
    )
