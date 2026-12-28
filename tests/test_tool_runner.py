import asyncio

import pytest

from server.thinking.llm import ToolCall, ToolResult
from server.tools.registry import TemporaryToolError, Tool, ToolError, ToolRegistry
from server.tools.runner import ToolRunner

CITY = {"city": {"type": "string", "description": "A city"}}


async def run_tool(run, inputs, tool_name="get_weather", time_limit=1.0):
    tool = Tool("get_weather", "Get the weather.", CITY, run, time_limit)
    runner = ToolRunner(ToolRegistry([tool]))
    return await runner.run(ToolCall("call_1", tool_name, inputs))


async def get_weather(city):
    return {"city": city, "sky": "clear sky"}


def problem(text):
    return ToolResult("call_1", {"error": text}, is_error=True)


@pytest.mark.asyncio
async def test_the_result_has_the_id_of_the_call():
    result = await run_tool(get_weather, {"city": "Pune"})
    assert result == ToolResult("call_1", {"city": "Pune", "sky": "clear sky"})
    assert not result.is_error


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("inputs", "text"),
    [
        ({}, "The input city is missing."),
        ({"city": 5}, "The input city must be a string."),
        ({"city": None}, "The input city must be a string."),
        ({"city": "Pune", "day": "Monday"}, "The tool has no input day."),
        (None, "The inputs are not a valid JSON object."),
        (["Pune"], "The inputs are not a valid JSON object."),
    ],
)
async def test_wrong_inputs_are_explained(inputs, text):
    assert await run_tool(get_weather, inputs) == problem(text)


@pytest.mark.asyncio
async def test_an_unknown_tool_is_explained():
    result = await run_tool(get_weather, {}, tool_name="book_flight")
    assert result == problem("There is no tool book_flight. You can use: get_weather.")


@pytest.mark.asyncio
async def test_the_tool_can_explain_a_problem():
    async def fail(city):
        raise ToolError(f"There is no city with the name {city}.")

    result = await run_tool(fail, {"city": "Qwxzy"})
    assert result == problem("There is no city with the name Qwxzy.")


@pytest.mark.asyncio
async def test_a_slow_tool_is_stopped():
    was_stopped = asyncio.Event()

    async def wait_forever(city):
        try:
            await asyncio.sleep(60)
        except asyncio.CancelledError:
            was_stopped.set()
            raise

    result = await run_tool(wait_forever, {"city": "Pune"}, time_limit=0.01)
    assert result == problem("The tool took too long.")
    assert was_stopped.is_set()


@pytest.mark.asyncio
async def test_details_of_our_mistakes_go_only_into_the_log(caplog):
    async def fail(city):
        raise KeyError("secret detail")

    assert await run_tool(fail, {"city": "Pune"}) == problem("The tool failed.")
    assert "secret detail" in caplog.text


@pytest.mark.asyncio
async def test_an_interruption_still_stops_the_tool():
    has_started = asyncio.Event()

    async def wait_forever(city):
        has_started.set()
        await asyncio.sleep(60)

    task = asyncio.create_task(run_tool(wait_forever, {"city": "Pune"}, time_limit=60))
    await has_started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.fixture
def run_two():
    """Runs two calls, and notes when each one starts and ends."""
    events = []

    async def run(city):
        events.append(f"{city} starts")
        await asyncio.sleep(0.02 if city == "Pune" else 0.01)
        events.append(f"{city} ends")
        return {"city": city}

    async def run_both(only_reads):
        first = Tool("first", "First.", CITY, run, only_reads=only_reads)
        second = Tool("second", "Second.", CITY, run)
        calls = [
            ToolCall("call_1", "first", {"city": "Pune"}),
            ToolCall("call_2", "second", {"city": "London"}),
        ]
        runner = ToolRunner(ToolRegistry([first, second]))
        if runner.only_read(calls):
            return events, await runner.run_all(calls)
        results = [None, None]
        await runner.run_in_order(calls, results, has_yes=False)
        return events, results

    return run_both


@pytest.mark.asyncio
async def test_lookups_run_together_and_keep_their_order(run_two):
    events, results = await run_two(only_reads=True)
    assert events == ["Pune starts", "London starts", "London ends", "Pune ends"]
    assert results == [
        ToolResult("call_1", {"city": "Pune"}),
        ToolResult("call_2", {"city": "London"}),
    ]


@pytest.mark.asyncio
async def test_nothing_overtakes_a_tool_that_changes_something(run_two):
    events, results = await run_two(only_reads=False)
    assert events == ["Pune starts", "Pune ends", "London starts", "London ends"]
    assert [result.call_id for result in results] == ["call_1", "call_2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("error", "failures", "only_reads", "tries", "works"),
    [
        (TemporaryToolError("No answer."), 1, True, 2, True),
        (TemporaryToolError("No answer."), 2, True, 2, False),
        (TemporaryToolError("No answer."), 1, False, 1, False),
        (ToolError("No such city."), 1, True, 1, False),
    ],
)
async def test_only_a_lookup_gets_a_second_try(
    error, failures, only_reads, tries, works
):
    cities = []

    async def run(city):
        cities.append(city)
        if len(cities) <= failures:
            raise error
        return {"city": city}

    tool = Tool("get_weather", "Get the weather.", CITY, run, only_reads=only_reads)
    call = ToolCall("call_1", "get_weather", {"city": "Pune"})
    result = await ToolRunner(ToolRegistry([tool])).run(call)
    assert len(cities) == tries
    assert result == (
        ToolResult("call_1", {"city": "Pune"}) if works else problem(str(error))
    )


@pytest.mark.asyncio
async def test_both_tries_share_the_time_limit():
    tries = []

    async def run(city):
        tries.append(city)
        await asyncio.sleep(0.03)
        raise TemporaryToolError("No answer.")

    result = await run_tool(run, {"city": "Pune"}, time_limit=0.05)
    assert result == problem("The tool took too long.")
    assert len(tries) == 2
