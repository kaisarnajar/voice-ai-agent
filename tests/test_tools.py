import httpx2
import pytest

from server.tools.registry import Tool, ToolError, ToolRegistry
from server.tools.weather import WeatherService, create_weather_tool

PUNE = {"name": "Pune", "country": "India", "latitude": 18.5, "longitude": 73.9}


async def do_nothing():
    return {}


def make_tool(name):
    return Tool(name, "Does nothing.", {}, do_nothing)


async def ask_weather(city, answer):
    transport = httpx2.MockTransport(answer)
    async with httpx2.AsyncClient(transport=transport) as client:
        return await create_weather_tool(WeatherService(client)).run(city=city)


def answer_with(places, weather_code=2):
    def answer(request):
        if request.url.path == "/v1/search":
            return httpx2.Response(200, json=places)
        current = {"temperature_2m": 30.7, "weather_code": weather_code}
        return httpx2.Response(200, json={"current": current})

    return answer


def test_the_registry_finds_a_tool_by_its_name():
    first, second = make_tool("first"), make_tool("second")
    registry = ToolRegistry([first, second])
    assert registry.get_all() == [first, second]
    assert registry.find("second") is second
    assert registry.find("third") is None


def test_two_tools_cannot_have_the_same_name():
    with pytest.raises(ValueError, match="Two tools have the name first"):
        ToolRegistry([make_tool("first"), make_tool("first")])


@pytest.mark.asyncio
async def test_the_weather_tool_only_reads_and_needs_a_city():
    async with httpx2.AsyncClient() as client:
        tool = create_weather_tool(WeatherService(client))
    assert tool.only_reads
    assert not tool.needs_confirmation
    assert tool.make_input_schema()["required"] == ["city"]


@pytest.mark.asyncio
async def test_the_weather_of_a_city():
    requests = []

    def answer(request):
        requests.append(request)
        return answer_with({"results": [PUNE]})(request)

    assert await ask_weather("Pune", answer) == {
        "city": "Pune",
        "country": "India",
        "temperature_celsius": 30.7,
        "sky": "partly cloudy",
    }
    assert requests[0].url.params["name"] == "Pune"
    assert requests[1].url.params["latitude"] == "18.5"
    assert requests[1].url.params["longitude"] == "73.9"


@pytest.mark.asyncio
async def test_a_new_weather_code_is_no_problem():
    weather = await ask_weather("Pune", answer_with({"results": [PUNE]}, 1000))
    assert weather["sky"] == "unknown"


@pytest.mark.asyncio
async def test_an_unknown_city_is_explained():
    with pytest.raises(ToolError, match="no city with the name Qwxzy"):
        await ask_weather("Qwxzy", answer_with({}))


@pytest.mark.asyncio
async def test_a_broken_weather_service_is_explained():
    with pytest.raises(ToolError, match="did not answer"):
        await ask_weather("Pune", lambda request: httpx2.Response(500))


@pytest.mark.asyncio
async def test_no_internet_is_explained():
    def fail(request):
        raise httpx2.ConnectError("no internet")

    with pytest.raises(ToolError, match="did not answer"):
        await ask_weather("Pune", fail)
