from server.services import Services
from server.tools.files import create_reading_tools, create_writing_tools
from server.tools.orders import OrderBook, create_order_status_tool
from server.tools.registry import ToolRegistry
from server.tools.weather import create_weather_tool


def create_tools(services: Services) -> ToolRegistry:
    """Every call gets its own tools, because it has its own orders."""
    tools = [
        create_weather_tool(services.weather),
        create_order_status_tool(OrderBook()),
    ]
    if services.workspace:
        tools += create_reading_tools(services.workspace)
        tools += create_writing_tools(services.workspace)
    return ToolRegistry(tools)
