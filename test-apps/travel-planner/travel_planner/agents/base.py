"""Base agent utilities: local tool execution and MCP remote execution."""

import asyncio
import concurrent.futures
import json
import os
from collections.abc import Callable
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

from travel_planner.tools import (
    book_flight,
    book_hotel,
    book_restaurant,
    book_transfer,
    cancel_flight,
    cancel_hotel,
    cancel_reservation,
    cancel_transfer,
    get_all_flight_bookings,
    get_all_hotel_bookings,
    get_all_reservations,
    get_all_transfer_bookings,
    get_flight_details,
    get_hotel_details,
    get_reservation_details,
    get_transfer_details,
    search_flights,
    search_hotels,
    search_restaurants,
    search_transfers,
)

_TOOL_MAP: dict[str, Any] = {
    "search_flights": search_flights,
    "book_flight": book_flight,
    "get_flight_details": get_flight_details,
    "cancel_flight": cancel_flight,
    "get_all_flight_bookings": get_all_flight_bookings,
    "search_hotels": search_hotels,
    "book_hotel": book_hotel,
    "get_hotel_details": get_hotel_details,
    "cancel_hotel": cancel_hotel,
    "get_all_hotel_bookings": get_all_hotel_bookings,
    "search_restaurants": search_restaurants,
    "book_restaurant": book_restaurant,
    "get_reservation_details": get_reservation_details,
    "cancel_reservation": cancel_reservation,
    "get_all_reservations": get_all_reservations,
    "search_transfers": search_transfers,
    "book_transfer": book_transfer,
    "get_transfer_details": get_transfer_details,
    "cancel_transfer": cancel_transfer,
    "get_all_transfer_bookings": get_all_transfer_bookings,
}


def _parse_arguments(arguments: dict[str, Any] | str) -> dict[str, Any] | str:
    """Parse tool arguments from a JSON string or dict.

    Returns the parsed dict on success, or a JSON error string on failure.
    """
    if isinstance(arguments, dict):
        return arguments
    try:
        parsed = json.loads(arguments)
    except json.JSONDecodeError:
        return json.dumps({"error": f"Invalid JSON arguments: {arguments}"})
    if not isinstance(parsed, dict):
        return json.dumps({"error": f"Arguments must be a JSON object, got: {type(parsed).__name__}"})
    return parsed


def execute_tool_call(function_name: str, arguments: dict[str, Any] | str) -> str:
    """Execute a tool call locally and return the result as a JSON string.

    Args:
        function_name: Name of the tool function to call.
        arguments: Dictionary of arguments or JSON string.

    Returns:
        JSON string of the tool result.
    """
    parsed_args = _parse_arguments(arguments)
    if isinstance(parsed_args, str):
        return parsed_args

    if function_name not in _TOOL_MAP:
        return json.dumps({"error": f"Unknown tool: {function_name}"})

    try:
        result = _TOOL_MAP[function_name](**parsed_args)
        print(f"[MCP TOOL] {function_name}({parsed_args}) -> {result}")
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


def mcp_tool_executor(url: str) -> Callable[[str, dict[str, Any] | str], str]:
    """Return a synchronous tool executor that calls tools on a remote MCP server.

    Args:
        url: The MCP server endpoint, e.g. ``http://localhost:8001/mcp``.

    Returns:
        A callable ``(function_name, arguments) -> json_str`` that dispatches
        each call to the running MCP server over streamable-HTTP.
    """

    def _normalize_tool_payload(function_name: str, texts: list[str]) -> str:
        """Normalize MCP text payloads to stable JSON strings.

        FastMCP may return list results as one TextContent per element, and for
        a single-element list it may return just one JSON object. For search
        tools we normalize this back to a JSON list for consistency.
        """
        if not texts:
            return json.dumps({"error": "empty response from MCP server"})

        if len(texts) > 1:
            try:
                return json.dumps([json.loads(text) for text in texts])
            except json.JSONDecodeError:
                return json.dumps(texts)

        try:
            parsed = json.loads(texts[0])
        except json.JSONDecodeError:
            return texts[0]

        if function_name.startswith("search_") and isinstance(parsed, dict):
            return json.dumps([parsed])
        return json.dumps(parsed)

    async def _call(function_name: str, arguments: dict[str, Any]) -> str:
        async with streamable_http_client(url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(function_name, arguments)
                texts = [block.text for block in result.content if isinstance(block, TextContent)]
                return _normalize_tool_payload(function_name, texts)

    def executor(function_name: str, arguments: dict[str, Any] | str) -> str:
        parsed_args = _parse_arguments(arguments)
        if isinstance(parsed_args, str):
            return parsed_args
        # asyncio.run() cannot be called from a running event loop (e.g. when
        # invoked from inside an async A2A handler).  Run the coroutine in a
        # dedicated thread that owns its own pristine event loop instead.
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, _call(function_name, parsed_args))
            return future.result()

    return executor


# ---------------------------------------------------------------------------
# Active executor – switches between remote MCP and local fallback based on
# the MCP_SERVER_URL environment variable.
# ---------------------------------------------------------------------------

_mcp_url = os.getenv("MCP_SERVER_URL")
tool_executor = mcp_tool_executor(_mcp_url) if _mcp_url else execute_tool_call

