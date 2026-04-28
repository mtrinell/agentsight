"""Transfer agent - handles transfer and car rental bookings."""
import json
from typing import Any

from ioa_observe.sdk.decorators import agent
from travel_planner.llm.router import call_llm_with_tools

from .tool_definitions import TRANSFER_TOOLS
from ..llm_client import LLMClient
from .base import tool_executor
from .state import TravelPlannerState


class TransferAgent:
    """
    Transfer agent that searches and books transfers and car rentals.
    """

    def __init__(self, llm_client: LLMClient):
        self.name = "transfer_agent"
        self.llm_client = llm_client

    @agent(name="transfer-agent", description="Searches and books transfers and car rentals")
    def __call__(self, state: TravelPlannerState) -> dict[str, Any]:
        """Search and book transfers or car rentals."""
        # Extract travel details
        destination = state.get("destination", "London")
        departure_date = state.get("departure_date", "2026-03-15")

        system_prompt = """You are a transfer booking assistant.

Use tools to arrange arrival mobility.
1) Call search_transfers for airport_transfer in the destination.
2) Optionally call search_transfers for car_rental if useful.
3) Select a best-fit option.
4) Call book_transfer with customer_name 'Traveler' for pickup at 10:00.

Return a concise confirmation after booking."""
        user_prompt = (
            f"Destination: {destination}\n"
            f"Pickup date: {departure_date}\n"
            "Target transfer type: airport_transfer"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        final_content, tool_results = call_llm_with_tools(
            agent_name=self.name,
            messages=messages,
            tools=TRANSFER_TOOLS,
            tool_executor=tool_executor,
            metadata={"step": "search_and_book_transfer"},
            max_iterations=6,
        )

        all_results: list[dict[str, Any]] = []
        bookings: list[dict[str, Any]] = []
        for tool_result in tool_results:
            function_name = tool_result["function_name"]
            result_str = tool_result["result"]
            try:
                parsed_result = json.loads(result_str)
            except json.JSONDecodeError:
                continue

            if function_name == "search_transfers" and isinstance(parsed_result, list):
                all_results.extend(parsed_result)
            if function_name == "book_transfer" and isinstance(parsed_result, dict) and parsed_result.get("success"):
                booking = parsed_result.get("booking")
                if isinstance(booking, dict):
                    bookings.append(booking)

        updates: dict[str, Any] = {
            "transfer_search_results": all_results,
            "transfer_bookings": bookings,
            "current_step": "summarize",
            "completed_steps": state.get("completed_steps", []) + ["transfer_agent"],
            "messages": state.get("messages", []) + [{"role": "assistant", "content": final_content}],
        }
        if not bookings:
            updates["errors"] = state.get("errors", []) + [
                f"Transfer booking failed for {destination}: no booking was completed. "
                f"{'No matching transfers found.' if not all_results else 'A transfer option was found but could not be booked.'}"
            ]
        return updates
