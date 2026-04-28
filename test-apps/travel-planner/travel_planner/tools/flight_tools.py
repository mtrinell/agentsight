"""Flight booking tools with mock persistent state."""
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from ioa_observe.sdk.decorators import tool

DATA_DIR = Path(__file__).parent.parent.parent / "data"
FLIGHTS_FILE = DATA_DIR / "flights.json"


def _load_flights_data() -> Dict[str, Any]:
    """Load flights data from JSON file."""
    with open(FLIGHTS_FILE, 'r') as f:
        return json.load(f)


def _save_flights_data(data: Dict[str, Any]) -> None:
    """Save flights data to JSON file."""
    with open(FLIGHTS_FILE, 'w') as f:
        json.dump(data, f, indent=2)


@tool(name="search_flights", application_id="travel-planner")
def search_flights(
    from_location: str,
    to_location: str,
    departure_date: str,
    passengers: int = 1,
    flight_class: str = "economy"
) -> List[Dict[str, Any]]:
    """
    Search for available flights.
    
    Args:
        from_location: Departure city
        to_location: Arrival city
        departure_date: Date in YYYY-MM-DD format
        passengers: Number of passengers
        flight_class: Class of travel (economy, business, first)
    
    Returns:
        List of available flights
    """
    data = _load_flights_data()
    
    results = []
    for flight in data["flights"]:
        # Match location and date
        if (flight["from"].lower() == from_location.lower() and
            flight["to"].lower() == to_location.lower() and
            flight["departure"].startswith(departure_date) and
            flight["class"] == flight_class.lower() and
            flight["available_seats"] >= passengers):
            results.append(flight)
    
    return results


@tool(name="book_flight", application_id="travel-planner")
def book_flight(
    flight_id: str,
    passenger_name: str,
    passengers: int = 1,
    email: str = "traveler@example.com"
) -> Dict[str, Any]:
    """
    Book a flight.
    
    Args:
        flight_id: ID of the flight to book
        passenger_name: Name of the passenger
        passengers: Number of passengers
        email: Contact email
    
    Returns:
        Booking confirmation details
    """
    data = _load_flights_data()
    
    # Find the flight
    flight = None
    for f in data["flights"]:
        if f["id"] == flight_id:
            flight = f
            break
    
    if not flight:
        return {"error": f"Flight {flight_id} not found"}
    
    if flight["available_seats"] < passengers:
        return {"error": "Not enough available seats"}
    
    # Create booking with full flight details
    booking_id = f"BK-FL-{len(data['bookings']) + 1:04d}"
    
    # Calculate check-in time (3 hours before departure for international flights)
    departure_dt = datetime.fromisoformat(flight["departure"])
    checkin_dt = departure_dt.replace(hour=max(0, departure_dt.hour - 3))
    
    booking = {
        "booking_id": booking_id,
        "flight_id": flight_id,
        "airline": flight["airline"],
        "from": flight["from"],
        "to": flight["to"],
        "departure": flight["departure"],
        "arrival": flight["arrival"],
        "checkin_time": checkin_dt.isoformat(),
        "passenger_name": passenger_name,
        "passengers": passengers,
        "email": email,
        "total_price": flight["price"] * passengers,
        "status": "confirmed",
        "booked_at": datetime.now().isoformat()
    }
    
    # Update available seats
    flight["available_seats"] -= passengers
    
    # Add booking
    data["bookings"].append(booking)
    
    # Save changes
    _save_flights_data(data)
    
    return {
        "success": True,
        "booking": booking,
        "flight": flight
    }


@tool(name="get_flight_details", application_id="travel-planner")
def get_flight_details(flight_id: str) -> Optional[Dict[str, Any]]:
    """
    Get details of a specific flight.
    
    Args:
        flight_id: ID of the flight
    
    Returns:
        Flight details or None if not found
    """
    data = _load_flights_data()
    
    for flight in data["flights"]:
        if flight["id"] == flight_id:
            return flight
    
    return None


@tool(name="cancel_flight", application_id="travel-planner")
def cancel_flight(booking_id: str) -> Dict[str, Any]:
    """
    Cancel a flight booking.
    
    Args:
        booking_id: ID of the booking to cancel
    
    Returns:
        Cancellation confirmation
    """
    data = _load_flights_data()
    
    # Find booking
    booking = None
    for b in data["bookings"]:
        if b["booking_id"] == booking_id:
            booking = b
            break
    
    if not booking:
        return {"error": f"Booking {booking_id} not found"}
    
    # Find flight and restore seats
    for flight in data["flights"]:
        if flight["id"] == booking["flight_id"]:
            flight["available_seats"] += booking["passengers"]
            break
    
    # Mark booking as cancelled
    booking["status"] = "cancelled"
    booking["cancelled_at"] = datetime.now().isoformat()
    
    _save_flights_data(data)
    
    return {
        "success": True,
        "message": f"Booking {booking_id} cancelled successfully"
    }


@tool(name="get_all_flight_bookings", application_id="travel-planner")
def get_all_bookings() -> List[Dict[str, Any]]:
    data = _load_flights_data()
    return data["bookings"]
