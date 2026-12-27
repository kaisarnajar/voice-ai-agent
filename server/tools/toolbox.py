import sys

from server.services import Services
from server.tools.commands import create_command_tool
from server.tools.files import create_reading_tools, create_writing_tools
from server.tools.opener import create_open_tools
from server.tools.orders import OrderBook, create_order_status_tool
from server.tools.registry import ToolRegistry
from server.tools.timers import Timers, create_timer_tools
from server.tools.weather import create_weather_tool
from server.tools.web import create_web_tools


def create_tools(services: Services, timers: Timers) -> ToolRegistry:
    """Every call gets its own tools, because it has its own orders and timers."""
    tools = [
        create_weather_tool(services.weather),
        create_order_status_tool(OrderBook()),
        *create_web_tools(services.web),
        *create_timer_tools(timers),
    ]
    if services.workspace:
        tools += create_reading_tools(services.workspace)
        tools += create_writing_tools(services.workspace)
        if services.commands:
            folder = services.workspace.folder
            tools.append(create_command_tool(services.commands, folder))
        if sys.platform == "darwin":
            tools += create_open_tools()
    return ToolRegistry(tools)
