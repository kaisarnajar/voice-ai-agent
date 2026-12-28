import json

from server.thinking.llm import ToolRound

MOST_LETTERS = 1500  # of the inputs or the result of one tool


def make_summary_input(messages: list[dict | ToolRound], older_summary: str) -> str:
    """As JSON, so that no text inside can look like the end of the conversation."""
    conversation = []
    for message in messages:
        if isinstance(message, ToolRound):
            conversation += describe_tool_round(message)
        else:
            who = "user" if message["role"] == "user" else "agent"
            conversation.append({who: message["content"]})
    summary_input = {"older_summary": older_summary, "conversation": conversation}
    return json.dumps(summary_input, ensure_ascii=False)


def describe_tool_round(tool_round: ToolRound) -> list[dict]:
    request = tool_round.request
    results = {result.call_id: result.content for result in tool_round.results}
    lines = [{"agent": request.text}] if request.text else []
    for call in request.tool_calls:
        lines.append(
            {
                "tool": call.tool_name,
                "inputs": shorten(call.inputs),
                "result": shorten(results[call.call_id]),
            }
        )
    return lines


def shorten(content: dict | None) -> dict | str | None:
    text = json.dumps(content, ensure_ascii=False)
    if len(text) <= MOST_LETTERS:
        return content
    return text[:MOST_LETTERS] + "… [the rest is left out]"
