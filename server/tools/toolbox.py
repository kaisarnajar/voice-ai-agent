from server.tools.orders import OrderBook, create_order_status_tool
from server.tools.registry import ToolRegistry
from server.tools.weather import WeatherService, create_weather_tool


def create_tools(weather: WeatherService) -> ToolRegistry:
    """Every call gets its own tools, because it has its own orders."""
    return ToolRegistry(
        [create_weather_tool(weather), create_order_status_tool(OrderBook())]
    )
