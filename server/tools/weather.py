import httpx2

from server.tools.registry import TemporaryToolError, Tool, WrongInputError

CITY_SEARCH_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

# The codes are explained at https://open-meteo.com/en/docs
SKY = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "freezing fog",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    56: "light freezing drizzle",
    57: "heavy freezing drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    66: "light freezing rain",
    67: "heavy freezing rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    77: "snow grains",
    80: "light rain showers",
    81: "rain showers",
    82: "violent rain showers",
    85: "light snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with light hail",
    97: "heavy thunderstorm",
    99: "thunderstorm with heavy hail",
}


class WeatherService:
    def __init__(self, client: httpx2.AsyncClient):
        self.client = client

    async def get_weather(self, city: str) -> dict:
        place = await self.find_place(city)
        answer = await self.fetch(
            WEATHER_URL,
            {
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,weather_code",
            },
        )
        weather = answer["current"]
        return {
            "city": place["name"],
            "country": place.get("country", "unknown"),
            "temperature_celsius": weather["temperature_2m"],
            "sky": SKY.get(weather["weather_code"], "unknown"),
        }

    async def find_place(self, city: str) -> dict:
        answer = await self.fetch(CITY_SEARCH_URL, {"name": city, "count": 1})
        places = answer.get("results")
        if not places:
            raise WrongInputError(f"There is no city with the name {city}.")
        return places[0]

    async def fetch(self, url: str, params: dict) -> dict:
        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
        except httpx2.HTTPError:
            raise TemporaryToolError("The weather service did not answer.") from None
        return response.json()


def create_weather_tool(weather: WeatherService) -> Tool:
    return Tool(
        name="get_weather",
        description=(
            "Get the current weather in a city. "
            "Use it whenever the user asks about the weather or the temperature now."
        ),
        inputs={
            "city": {
                "type": "string",
                "description": "Only the city name, in English, for example Pune",
            }
        },
        run=weather.get_weather,
        activity="Checking the weather…",
    )
