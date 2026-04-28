"""Flight agent - handles flight search and booking."""
import json
from typing import Any

from ioa_observe.sdk.decorators import agent
from travel_planner.llm.router import call_llm_with_tools

from .tool_definitions import FLIGHT_TOOLS
from ..llm_client import LLMClient
from .base import tool_executor
from .state import TravelPlannerState


class FlightAgent:
    """
    Flight agent that searches and books flights.
    """

    def __init__(self, llm_client: LLMClient):
        self.name = "flight_agent"
        self.llm_client = llm_client

    @agent(name="flight-agent", description="Searches and books flights for the travel plan")
    def __call__(self, state: TravelPlannerState) -> dict[str, Any]:
        # Extract travel details
        origin = state.get("origin", "New York")
        destination = state.get("destination", "London")
        departure_date = state.get("departure_date", "2026-03-15")
        travelers = state.get("travelers", 1)

        system_prompt = """You are a flight booking assistant.

Use tools to complete flight booking.
1) Call search_flights with user trip details.
2) Select the best option balancing price and schedule.
3) Call book_flight with passenger_name 'Traveler' and passengers count.

Return a concise confirmation after booking."""
        user_prompt = (
            f"Origin: {origin}\n"
            f"Destination: {destination}\n"
            f"Departure date: {departure_date}\n"
            f"Travelers: {travelers}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        final_content, tool_results = call_llm_with_tools(
            agent_name=self.name,
            messages=messages,
            tools=FLIGHT_TOOLS,
            tool_executor=tool_executor,
            metadata={"step": "search_and_book_flight"},
            max_iterations=5,
        )

        search_results: list[dict[str, Any]] = []
        bookings: list[dict[str, Any]] = []
        for tool_result in tool_results:
            function_name = tool_result["function_name"]
            result_str = tool_result["result"]
            try:
                parsed_result = json.loads(result_str)
            except json.JSONDecodeError:
                continue

            if function_name == "search_flights" and isinstance(parsed_result, list):
                search_results = parsed_result
            if function_name == "book_flight" and isinstance(parsed_result, dict) and parsed_result.get("success"):
                booking = parsed_result.get("booking")
                if isinstance(booking, dict):
                    bookings.append(booking)

        if search_results:
            return {
                "flight_search_results": search_results,
                "flight_bookings": bookings,
                "current_step": "hotel_search",
                "completed_steps": state.get("completed_steps", []) + ["flight_agent"],
                "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
            }

        return {
            "flight_search_results": [],
            "flight_bookings": [],
            "current_step": "hotel_search",
            "completed_steps": state.get("completed_steps", []) + ["flight_agent"],
            "errors": state.get("errors", []) + ["No flights found"],
            "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
        }
