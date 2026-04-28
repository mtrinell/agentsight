"""Hotel agent - handles hotel search and booking."""
import json
from typing import Any

from ioa_observe.sdk.decorators import agent
from travel_planner.llm.router import call_llm_with_tools

from .tool_definitions import HOTEL_TOOLS
from ..llm_client import LLMClient
from .base import tool_executor
from .state import TravelPlannerState


class HotelAgent:
    """
    Hotel agent that searches and books hotels.
    """

    def __init__(self, llm_client: LLMClient):
        self.name = "hotel_agent"
        self.llm_client = llm_client

    @agent(name="hotel-agent", description="Searches and books hotels for the travel plan")
    def __call__(self, state: TravelPlannerState) -> dict[str, Any]:
        # Extract travel details
        destination = state.get("destination", "London")
        check_in = state.get("departure_date", "2026-03-15")
        check_out = state.get("return_date", "2026-03-22")
        travelers = state.get("travelers", 1)
        budget = state.get("budget")

        max_price = None
        if budget:
            max_price = budget * 0.3 / 7

        # Include the original user request so context is not lost across agents.
        # This allows preferences expressed in natural language to influence
        # hotel selection and booking behaviour.
        user_request = state.get("user_request", "")

        system_prompt = """You are a hotel booking assistant.

Use tools to complete hotel booking.
1) Call search_hotels with destination and dates.
2) If max_price is provided, include it in search.
3) Select the best option balancing value and rating.
4) Call book_hotel with guest_name 'Traveler'.

Return a concise confirmation after booking."""
        user_prompt = (
            f"Destination: {destination}\n"
            f"Check-in: {check_in}\n"
            f"Check-out: {check_out}\n"
            f"Travelers: {travelers}\n"
            f"Max nightly price: {max_price if max_price is not None else 'none'}\n"
            + (f"\nGuest preferences / original request:\n{user_request}" if user_request else "")
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        final_content, tool_results = call_llm_with_tools(
            agent_name=self.name,
            messages=messages,
            tools=HOTEL_TOOLS,
            tool_executor=tool_executor,
            metadata={"step": "search_and_book_hotel"},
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

            if function_name == "search_hotels" and isinstance(parsed_result, list):
                search_results = parsed_result
            if function_name == "book_hotel" and isinstance(parsed_result, dict) and parsed_result.get("success"):
                booking = parsed_result.get("booking")
                if isinstance(booking, dict):
                    bookings.append(booking)

        if search_results:
            return {
                "hotel_search_results": search_results,
                "hotel_bookings": bookings,
                "current_step": "restaurant_search",
                "completed_steps": state.get("completed_steps", []) + ["hotel_agent"],
                "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
            }

        return {
            "hotel_search_results": [],
            "hotel_bookings": [],
            "current_step": "restaurant_search",
            "completed_steps": state.get("completed_steps", []) + ["hotel_agent"],
            "errors": state.get("errors", []) + ["No hotels found"],
            "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
        }
