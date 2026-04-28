"""Restaurant agent - handles restaurant search and reservations."""
import json
from typing import Any

from ioa_observe.sdk.decorators import agent
from travel_planner.llm.router import call_llm_with_tools

from .tool_definitions import RESTAURANT_TOOLS
from ..llm_client import LLMClient
from .base import tool_executor
from .state import TravelPlannerState


class RestaurantAgent:
    """
    Restaurant agent that searches and books restaurant reservations.
    """

    def __init__(self, llm_client: LLMClient):
        self.name = "restaurant_agent"
        self.llm_client = llm_client

    @agent(name="restaurant-agent", description="Searches and books restaurant reservations")
    def __call__(self, state: TravelPlannerState) -> dict[str, Any]:
        """Search and book restaurant reservations."""
        # Extract travel details
        destination = state.get("destination", "London")
        departure_date = state.get("departure_date", "2026-03-15")
        preferences = state.get("preferences", {})
        travelers = state.get("travelers", 1)

        cuisine = preferences.get("cuisine")

        system_prompt = """You are a restaurant booking assistant.

Use tools to complete one dinner reservation.
1) Call search_restaurants for the destination without specifying a time (omit the time parameter) so you see all available slots.
2) If cuisine preference exists, include it in search.
3) From the results, pick the highest-rated option and choose any available slot (prefer evening if available).
4) Call book_restaurant with guest_name 'Traveler' using the exact time value from available_slots.

Return a concise confirmation after booking. If no restaurants are found, clearly state that no reservation could be made."""
        user_prompt = (
            f"Destination: {destination}\n"
            f"Date: {departure_date}\n"
            f"Travelers: {travelers}\n"
            f"Cuisine preference: {cuisine if cuisine else 'none'}"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        final_content, tool_results = call_llm_with_tools(
            agent_name=self.name,
            messages=messages,
            tools=RESTAURANT_TOOLS,
            tool_executor=tool_executor,
            metadata={"step": "search_and_book_restaurant"},
            max_iterations=5,
        )

        search_results: list[dict[str, Any]] = []
        reservations: list[dict[str, Any]] = []
        for tool_result in tool_results:
            function_name = tool_result["function_name"]
            result_str = tool_result["result"]
            try:
                parsed_result = json.loads(result_str)
            except json.JSONDecodeError:
                continue

            if function_name == "search_restaurants" and isinstance(parsed_result, list):
                search_results = parsed_result
            if function_name == "book_restaurant" and isinstance(parsed_result, dict) and parsed_result.get("success"):
                reservation = parsed_result.get("reservation")
                if isinstance(reservation, dict):
                    reservations.append(reservation)

        updates: dict[str, Any] = {
            "restaurant_search_results": search_results,
            "restaurant_reservations": reservations,
            "current_step": "transfer_search",
            "completed_steps": state.get("completed_steps", []) + ["restaurant_agent"],
            "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
        }
        if not reservations:
            updates["errors"] = state.get("errors", []) + [
                f"Restaurant reservation failed for {destination}: no booking was completed. "
                f"{'No matching restaurants found.' if not search_results else 'A suitable time slot could not be confirmed.'}"
            ]
        return updates
