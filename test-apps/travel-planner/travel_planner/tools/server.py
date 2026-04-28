"""MCP server for travel planner tools."""

import argparse
import os

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse

from travel_planner.logging_utils import init_observe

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

mcp = FastMCP("travel-planner")


# ---------------------------------------------------------------------------
# Flights
# ---------------------------------------------------------------------------


@mcp.tool(name="search_flights")
def search_flights_tool(
    from_location: str,
    to_location: str,
    departure_date: str,
    passengers: int = 1,
    flight_class: str = "economy",
) -> list:
    """Search for available flights between two cities."""
    return search_flights(
        from_location=from_location,
        to_location=to_location,
        departure_date=departure_date,
        passengers=passengers,
        flight_class=flight_class,
    )


@mcp.tool(name="book_flight")
def book_flight_tool(
    flight_id: str,
    passenger_name: str,
    passengers: int = 1,
    email: str = "traveler@example.com",
) -> dict:
    """Book a flight by ID."""
    return book_flight(
        flight_id=flight_id,
        passenger_name=passenger_name,
        passengers=passengers,
        email=email,
    )


@mcp.tool(name="get_flight_details")
def get_flight_details_tool(flight_id: str) -> dict | None:
    """Get full details for a specific flight."""
    return get_flight_details(flight_id=flight_id)


@mcp.tool(name="cancel_flight")
def cancel_flight_tool(booking_id: str) -> dict:
    """Cancel a flight booking by booking ID."""
    return cancel_flight(booking_id=booking_id)


@mcp.tool(name="get_all_flight_bookings")
def get_all_flight_bookings_tool() -> list:
    """Return all current flight bookings."""
    return get_all_flight_bookings()


# ---------------------------------------------------------------------------
# Hotels
# ---------------------------------------------------------------------------


@mcp.tool(name="search_hotels")
def search_hotels_tool(
    location: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    min_rating: float = 0.0,
    max_price: float | None = None,
) -> list:
    """Search for available hotels in a location."""
    return search_hotels(
        location=location,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        min_rating=min_rating,
        max_price=max_price,
    )


@mcp.tool(name="book_hotel")
def book_hotel_tool(
    hotel_id: str,
    guest_name: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    email: str = "traveler@example.com",
) -> dict:
    """Book a hotel room."""
    return book_hotel(
        hotel_id=hotel_id,
        guest_name=guest_name,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        email=email,
    )


@mcp.tool(name="get_hotel_details")
def get_hotel_details_tool(hotel_id: str) -> dict | None:
    """Get full details for a specific hotel."""
    return get_hotel_details(hotel_id=hotel_id)


@mcp.tool(name="cancel_hotel")
def cancel_hotel_tool(booking_id: str) -> dict:
    """Cancel a hotel booking by booking ID."""
    return cancel_hotel(booking_id=booking_id)


@mcp.tool(name="get_all_hotel_bookings")
def get_all_hotel_bookings_tool() -> list:
    """Return all current hotel bookings."""
    return get_all_hotel_bookings()


# ---------------------------------------------------------------------------
# Restaurants
# ---------------------------------------------------------------------------


@mcp.tool(name="search_restaurants")
def search_restaurants_tool(
    location: str,
    cuisine: str | None = None,
    date: str | None = None,
    time: str | None = None,
    min_rating: float = 0.0,
) -> list:
    """Search for restaurants in a location."""
    return search_restaurants(
        location=location,
        cuisine=cuisine,
        date=date,
        time=time,
        min_rating=min_rating,
    )


@mcp.tool(name="book_restaurant")
def book_restaurant_tool(
    restaurant_id: str,
    guest_name: str,
    date: str,
    time: str,
    party_size: int = 2,
    email: str = "traveler@example.com",
) -> dict:
    """Book a restaurant reservation."""
    return book_restaurant(
        restaurant_id=restaurant_id,
        guest_name=guest_name,
        date=date,
        time=time,
        party_size=party_size,
        email=email,
    )


@mcp.tool(name="get_reservation_details")
def get_reservation_details_tool(reservation_id: str) -> dict | None:
    """Get details for a specific restaurant reservation."""
    return get_reservation_details(reservation_id=reservation_id)


@mcp.tool(name="cancel_reservation")
def cancel_reservation_tool(reservation_id: str) -> dict:
    """Cancel a restaurant reservation by reservation ID."""
    return cancel_reservation(reservation_id=reservation_id)


@mcp.tool(name="get_all_reservations")
def get_all_reservations_tool() -> list:
    """Return all current restaurant reservations."""
    return get_all_reservations()


# ---------------------------------------------------------------------------
# Transfers
# ---------------------------------------------------------------------------


@mcp.tool(name="search_transfers")
def search_transfers_tool(
    location: str,
    transfer_type: str | None = None,
    from_location: str | None = None,
    to_location: str | None = None,
) -> list:
    """Search for available transfers or car rentals."""
    return search_transfers(
        location=location,
        transfer_type=transfer_type,
        from_location=from_location,
        to_location=to_location,
    )


@mcp.tool(name="book_transfer")
def book_transfer_tool(
    transfer_id: str,
    customer_name: str,
    pickup_date: str,
    pickup_time: str | None = None,
    days: int = 1,
    email: str = "traveler@example.com",
) -> dict:
    """Book a transfer or car rental."""
    return book_transfer(
        transfer_id=transfer_id,
        customer_name=customer_name,
        pickup_date=pickup_date,
        pickup_time=pickup_time,
        days=days,
        email=email,
    )


@mcp.tool(name="get_transfer_details")
def get_transfer_details_tool(transfer_id: str) -> dict | None:
    """Get details for a specific transfer."""
    return get_transfer_details(transfer_id=transfer_id)


@mcp.tool(name="cancel_transfer")
def cancel_transfer_tool(booking_id: str) -> dict:
    """Cancel a transfer booking by booking ID."""
    return cancel_transfer(booking_id=booking_id)


@mcp.tool(name="get_all_transfer_bookings")
def get_all_transfer_bookings_tool() -> list:
    """Return all current transfer/car-rental bookings."""
    return get_all_transfer_bookings()


@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    """Health check endpoint for container probes."""
    return JSONResponse({"status": "ok"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Travel Planner MCP server")
    parser.add_argument("--http", action="store_true", help="Run as HTTP server (streamable-http transport)")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()

    if args.http:
        mcp.settings.host = args.host
        mcp.settings.port = args.port
        # Disable DNS-rebinding protection so Docker service-name hostnames
        # (e.g. "travel-planner-mcp") are accepted.  This is safe inside a
        # private Docker network where external clients cannot reach the server.
        mcp.settings.transport_security = TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        )
        init_observe("travel-planner-mcp")
        mcp.run(transport="streamable-http")
    else:
        init_observe("travel-planner-mcp")
        mcp.run(transport="stdio")
