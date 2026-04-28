"""Typed tool definitions used for LLM tool-calling in travel agents."""

from typing import Any


def search_flights(
    from_location: str,
    to_location: str,
    departure_date: str,
    passengers: int = 1,
    flight_class: str = "economy",
) -> list[dict[str, Any]]:
    """Search for flights between cities for a specific date and passenger count."""
    raise NotImplementedError


def book_flight(
    flight_id: str,
    passenger_name: str,
    passengers: int = 1,
    email: str = "traveler@example.com",
) -> dict[str, Any]:
    """Book a selected flight and return booking details."""
    raise NotImplementedError


def search_hotels(
    location: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    min_rating: float = 0.0,
    max_price: float | None = None,
) -> list[dict[str, Any]]:
    """Search for hotels in a location for the requested stay dates."""
    raise NotImplementedError


def book_hotel(
    hotel_id: str,
    guest_name: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    email: str = "traveler@example.com",
) -> dict[str, Any]:
    """Book a hotel and return reservation details."""
    raise NotImplementedError


def search_restaurants(
    location: str,
    cuisine: str | None = None,
    date: str | None = None,
    time: str | None = None,
    min_rating: float = 0.0,
) -> list[dict[str, Any]]:
    """Search for restaurant options matching location and optional preferences."""
    raise NotImplementedError


def book_restaurant(
    restaurant_id: str,
    guest_name: str,
    date: str,
    time: str,
    party_size: int = 2,
    email: str = "traveler@example.com",
) -> dict[str, Any]:
    """Book a restaurant reservation and return booking details."""
    raise NotImplementedError


def search_transfers(
    location: str,
    transfer_type: str | None = None,
    from_location: str | None = None,
    to_location: str | None = None,
) -> list[dict[str, Any]]:
    """Search for airport transfers or car-rental options in a destination."""
    raise NotImplementedError


def book_transfer(
    transfer_id: str,
    customer_name: str,
    pickup_date: str,
    pickup_time: str | None = None,
    days: int = 1,
    email: str = "traveler@example.com",
) -> dict[str, Any]:
    """Book a transfer or rental and return booking details."""
    raise NotImplementedError


FLIGHT_TOOLS = [search_flights, book_flight]
HOTEL_TOOLS = [search_hotels, book_hotel]
RESTAURANT_TOOLS = [search_restaurants, book_restaurant]
TRANSFER_TOOLS = [search_transfers, book_transfer]
