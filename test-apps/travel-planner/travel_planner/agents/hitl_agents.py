"""
Human-in-the-Loop (HITL) agent nodes for the travel planner workflow.

Each node searches for options, interrupts to present them to the user,
then books the user-selected option (or skips if requested).
"""
from __future__ import annotations

import re
from typing import Any

from langgraph.types import interrupt

from travel_planner.tools import (
    book_flight,
    book_hotel,
    book_restaurant,
    book_transfer,
    search_flights,
    search_hotels,
    search_restaurants,
    search_transfers,
)

from .state import TravelPlannerState


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _parse_option_choice(user_input: str, num_options: int) -> int:
    """Return a 0-based index from user input like 'option 2' or '2'.

    Falls back to index 0 when parsing fails.
    """
    text = user_input.strip().lower()
    # Try "option N", "choice N", "N"
    match = re.search(r"\b(\d+)\b", text)
    if match:
        idx = int(match.group(1)) - 1
        if 0 <= idx < num_options:
            return idx
    return 0  # default to first option


def _is_skip(user_input: str) -> bool:
    return user_input.strip().lower() in {"skip", "none", "no", "pass", "0"}


# ---------------------------------------------------------------------------
# HITL flight node
# ---------------------------------------------------------------------------

def flight_agent_hitl(state: TravelPlannerState) -> dict[str, Any]:
    """Search flights, interrupt to present options, then book chosen option."""
    origin = state.get("origin", "New York")
    destination = state.get("destination", "London")
    departure_date = state.get("departure_date", "2026-03-15")
    travelers = state.get("travelers", 1)

    # 1. Search
    options = search_flights(
        from_location=origin,
        to_location=destination,
        departure_date=departure_date,
        passengers=travelers,
    )

    if not options:
        return {
            "flight_search_results": [],
            "flight_bookings": [],
            "current_step": "hotel_search",
            "completed_steps": state.get("completed_steps", []) + ["flight_agent"],
            "errors": state.get("errors", []) + ["No flights found"],
        }

    # 2. Format options for display
    lines = ["✈️  **Available Flight Options:**\n"]
    for i, f in enumerate(options, 1):
        price = f.get("price", 0) * travelers
        lines.append(
            f"Option {i}: {f.get('airline', '?')} {f.get('id', '')} | "
            f"{f.get('from', '')} → {f.get('to', '')} | "
            f"Dep: {f.get('departure', '')} | Arr: {f.get('arrival', '')} | "
            f"${price:.2f} total"
        )
    lines.append("\nReply with 'option N' to select (e.g. 'option 2') or 'skip' to skip flights.")
    message = "\n".join(lines)

    # 3. Interrupt – execution pauses here until the user replies
    user_choice: str = interrupt({
        "step": "flight",
        "options": options,
        "message": message,
    })

    # 4. Book selected option
    if _is_skip(user_choice):
        return {
            "flight_search_results": options,
            "flight_bookings": [],
            "current_step": "hotel_search",
            "completed_steps": state.get("completed_steps", []) + ["flight_agent"],
        }

    idx = _parse_option_choice(user_choice, len(options))
    selected = options[idx]
    result = book_flight(
        flight_id=selected["id"],
        passenger_name="Traveler",
        passengers=travelers,
    )
    bookings = [result["booking"]] if result.get("success") and result.get("booking") else []

    return {
        "flight_search_results": options,
        "flight_bookings": bookings,
        "current_step": "hotel_search",
        "completed_steps": state.get("completed_steps", []) + ["flight_agent"],
        "messages": state.get("messages", []) + [
            {"role": "assistant", "content": f"Booked flight: {selected.get('id')} ({selected.get('airline')})"}  
        ],
    }


# ---------------------------------------------------------------------------
# HITL hotel node
# ---------------------------------------------------------------------------

def hotel_agent_hitl(state: TravelPlannerState) -> dict[str, Any]:
    """Search hotels, interrupt to present options, then book chosen option."""
    destination = state.get("destination", "London")
    check_in = state.get("departure_date", "2026-03-15")
    check_out = state.get("return_date", "2026-03-22")
    guests = state.get("travelers", 1)

    # In HITL mode the user picks, so present all available hotels without
    # a hard price cap (user can decide based on their own budget preference).
    options = search_hotels(
        location=destination,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
    )

    if not options:
        return {
            "hotel_search_results": [],
            "hotel_bookings": [],
            "current_step": "restaurant_search",
            "completed_steps": state.get("completed_steps", []) + ["hotel_agent"],
            "errors": state.get("errors", []) + ["No hotels found"],
        }

    lines = ["🏨  **Available Hotel Options:**\n"]
    for i, h in enumerate(options, 1):
        lines.append(
            f"Option {i}: {h.get('name', h.get('id', '?'))} ({h.get('id', '')}) | "
            f"⭐ {h.get('rating', '?')} | "
            f"${h.get('price_per_night', 0):.2f}/night | "
            f"{h.get('location', destination)}"
        )
    lines.append("\nReply with 'option N' to select or 'skip' to skip hotels.")
    message = "\n".join(lines)

    user_choice: str = interrupt({
        "step": "hotel",
        "options": options,
        "message": message,
    })

    if _is_skip(user_choice):
        return {
            "hotel_search_results": options,
            "hotel_bookings": [],
            "current_step": "restaurant_search",
            "completed_steps": state.get("completed_steps", []) + ["hotel_agent"],
        }

    idx = _parse_option_choice(user_choice, len(options))
    selected = options[idx]
    result = book_hotel(
        hotel_id=selected["id"],
        guest_name="Traveler",
        check_in=check_in,
        check_out=check_out,
        guests=guests,
    )
    bookings = [result["booking"]] if result.get("success") and result.get("booking") else []

    return {
        "hotel_search_results": options,
        "hotel_bookings": bookings,
        "current_step": "restaurant_search",
        "completed_steps": state.get("completed_steps", []) + ["hotel_agent"],
        "messages": state.get("messages", []) + [
            {"role": "assistant", "content": f"Booked hotel: {selected.get('name', selected.get('id'))}"}  
        ],
    }


# ---------------------------------------------------------------------------
# HITL restaurant node
# ---------------------------------------------------------------------------

def restaurant_agent_hitl(state: TravelPlannerState) -> dict[str, Any]:
    """Search restaurants, interrupt to present options, then book chosen option."""
    destination = state.get("destination", "London")
    departure_date = state.get("departure_date", "2026-03-15")
    travelers = state.get("travelers", 1)
    preferences = state.get("preferences", {})
    cuisine = preferences.get("cuisine") if preferences else None

    options = search_restaurants(
        location=destination,
        date=departure_date,
        cuisine=cuisine,
    )
    # Filter to only restaurants that have at least one available slot
    options = [r for r in options if r.get("available_slots")]

    if not options:
        return {
            "restaurant_search_results": [],
            "restaurant_reservations": [],
            "current_step": "transfer_search",
            "completed_steps": state.get("completed_steps", []) + ["restaurant_agent"],
            "errors": state.get("errors", []) + ["No restaurants found"],
        }

    lines = ["🍽️  **Available Restaurant Options:**\n"]
    for i, r in enumerate(options, 1):
        slots = ", ".join(r.get("available_slots", [])[:3])
        lines.append(
            f"Option {i}: {r.get('name', r.get('id', '?'))} ({r.get('id', '')}) | "
            f"Cuisine: {r.get('cuisine', '?')} | "
            f"⭐ {r.get('rating', '?')} | "
            f"Times: {slots}"
        )
    lines.append("\nReply with 'option N' to select or 'skip' to skip restaurant bookings.")
    message = "\n".join(lines)

    user_choice: str = interrupt({
        "step": "restaurant",
        "options": options,
        "message": message,
    })

    if _is_skip(user_choice):
        return {
            "restaurant_search_results": options,
            "restaurant_reservations": [],
            "current_step": "transfer_search",
            "completed_steps": state.get("completed_steps", []) + ["restaurant_agent"],
        }

    idx = _parse_option_choice(user_choice, len(options))
    selected = options[idx]
    # Use the first available time slot for this restaurant
    booking_time = selected.get("available_slots", ["19:00"])[0]
    result = book_restaurant(
        restaurant_id=selected["id"],
        guest_name="Traveler",
        date=departure_date,
        time=booking_time,
        party_size=travelers,
    )
    reservations = [result["reservation"]] if result.get("success") and result.get("reservation") else []

    return {
        "restaurant_search_results": options,
        "restaurant_reservations": reservations,
        "current_step": "transfer_search",
        "completed_steps": state.get("completed_steps", []) + ["restaurant_agent"],
        "messages": state.get("messages", []) + [
            {"role": "assistant", "content": f"Reserved restaurant: {selected.get('name', selected.get('id'))}"}  
        ],
    }


# ---------------------------------------------------------------------------
# HITL transfer node
# ---------------------------------------------------------------------------

def transfer_agent_hitl(state: TravelPlannerState) -> dict[str, Any]:
    """Search transfers, interrupt to present options, then book chosen option."""
    destination = state.get("destination", "London")
    departure_date = state.get("departure_date", "2026-03-15")

    options = search_transfers(location=destination, transfer_type="airport_transfer")
    # Airport-transfer records often have no "location" field – fall back to
    # all-location search and keep any airport_transfer entries found there.
    if not options:
        all_options = search_transfers(location=destination)
        airport_options = [t for t in all_options if t.get("type") == "airport_transfer"]
        options = airport_options if airport_options else all_options

    if not options:
        return {
            "transfer_search_results": [],
            "transfer_bookings": [],
            "current_step": "summarize",
            "completed_steps": state.get("completed_steps", []) + ["transfer_agent"],
            "errors": state.get("errors", []) + ["No transfers found"],
        }

    lines = ["🚗  **Available Transfer Options:**\n"]
    for i, t in enumerate(options, 1):
        price = t.get("price", t.get("price_per_day", 0))
        lines.append(
            f"Option {i}: {t.get('provider', t.get('id', '?'))} ({t.get('id', '')}) | "
            f"Type: {t.get('type', '?')} | "
            f"${price:.2f} | "
            f"{t.get('from', '')} → {t.get('to', t.get('location', destination))}"
        )
    lines.append("\nReply with 'option N' to select or 'skip' to skip transfers.")
    message = "\n".join(lines)

    user_choice: str = interrupt({
        "step": "transfer",
        "options": options,
        "message": message,
    })

    if _is_skip(user_choice):
        return {
            "transfer_search_results": options,
            "transfer_bookings": [],
            "current_step": "summarize",
            "completed_steps": state.get("completed_steps", []) + ["transfer_agent"],
        }

    idx = _parse_option_choice(user_choice, len(options))
    selected = options[idx]
    result = book_transfer(
        transfer_id=selected["id"],
        customer_name="Traveler",
        pickup_date=departure_date,
        pickup_time="10:00",
    )
    bookings = [result["booking"]] if result.get("success") and result.get("booking") else []

    return {
        "transfer_search_results": options,
        "transfer_bookings": bookings,
        "current_step": "summarize",
        "completed_steps": state.get("completed_steps", []) + ["transfer_agent"],
        "messages": state.get("messages", []) + [
            {"role": "assistant", "content": f"Booked transfer: {selected.get('provider', selected.get('id'))}"}  
        ],
    }
