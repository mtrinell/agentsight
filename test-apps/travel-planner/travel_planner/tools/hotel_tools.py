"""Hotel booking tools with mock persistent state."""
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from ioa_observe.sdk.decorators import tool

DATA_DIR = Path(__file__).parent.parent.parent / "data"
HOTELS_FILE = DATA_DIR / "hotels.json"


def _load_hotels_data() -> Dict[str, Any]:
    """Load hotels data from JSON file."""
    with open(HOTELS_FILE, 'r') as f:
        return json.load(f)


def _save_hotels_data(data: Dict[str, Any]) -> None:
    """Save hotels data to JSON file."""
    with open(HOTELS_FILE, 'w') as f:
        json.dump(data, f, indent=2)


@tool(name="search_hotels", application_id="travel-planner")
def search_hotels(
    location: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    min_rating: float = 0.0,
    max_price: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Search for available hotels.
    
    Args:
        location: City or area
        check_in: Check-in date (YYYY-MM-DD)
        check_out: Check-out date (YYYY-MM-DD)
        guests: Number of guests
        min_rating: Minimum hotel rating
        max_price: Maximum price per night
    
    Returns:
        List of available hotels
    """
    data = _load_hotels_data()
    
    results = []
    for hotel in data["hotels"]:
        # Match location and availability
        if (hotel["location"].lower() == location.lower() and
            hotel["available_rooms"] > 0 and
            hotel["rating"] >= min_rating):
            
            # Check price if specified
            if max_price and hotel["price_per_night"] > max_price:
                continue
            
            results.append(hotel)
    
    return results


@tool(name="book_hotel", application_id="travel-planner")
def book_hotel(
    hotel_id: str,
    guest_name: str,
    check_in: str,
    check_out: str,
    guests: int = 1,
    email: str = "traveler@example.com",
) -> Dict[str, Any]:
    """
    Book a hotel room.
    
    Args:
        hotel_id: ID of the hotel
        guest_name: Name of the guest
        check_in: Check-in date (YYYY-MM-DD)
        check_out: Check-out date (YYYY-MM-DD)
        guests: Number of guests
        email: Contact email
    
    Returns:
        Booking confirmation details
    """
    data = _load_hotels_data()
    
    # Find the hotel
    hotel = None
    for h in data["hotels"]:
        if h["id"] == hotel_id:
            hotel = h
            break
    
    if not hotel:
        return {"error": f"Hotel {hotel_id} not found"}
    
    if hotel["available_rooms"] < 1:
        return {"error": "No rooms available"}
    
    # Calculate nights
    check_in_date = datetime.fromisoformat(check_in)
    check_out_date = datetime.fromisoformat(check_out)
    nights = (check_out_date - check_in_date).days
    
    # Create booking
    booking_id = f"BK-HT-{len(data['bookings']) + 1:04d}"
    booking = {
        "booking_id": booking_id,
        "hotel_id": hotel_id,
        "guest_name": guest_name,
        "check_in": check_in,
        "check_out": check_out,
        "nights": nights,
        "guests": guests,
        "email": email,
        "total_price": hotel["price_per_night"] * nights,
        "status": "confirmed",
        "booked_at": datetime.now().isoformat()
    }
    
    # Update available rooms
    hotel["available_rooms"] -= 1
    
    # Add booking
    data["bookings"].append(booking)
    
    # Save changes
    _save_hotels_data(data)
    
    return {
        "success": True,
        "booking": booking,
        "hotel": hotel
    }


@tool(name="get_hotel_details", application_id="travel-planner")
def get_hotel_details(hotel_id: str) -> Optional[Dict[str, Any]]:
    """
    Get details of a specific hotel.
    
    Args:
        hotel_id: ID of the hotel
    
    Returns:
        Hotel details or None if not found
    """
    data = _load_hotels_data()
    
    for hotel in data["hotels"]:
        if hotel["id"] == hotel_id:
            return hotel
    
    return None


@tool(name="cancel_hotel", application_id="travel-planner")
def cancel_hotel(booking_id: str) -> Dict[str, Any]:
    """
    Cancel a hotel booking.
    
    Args:
        booking_id: ID of the booking to cancel
    
    Returns:
        Cancellation confirmation
    """
    data = _load_hotels_data()
    
    # Find booking
    booking = None
    for b in data["bookings"]:
        if b["booking_id"] == booking_id:
            booking = b
            break
    
    if not booking:
        return {"error": f"Booking {booking_id} not found"}
    
    # Find hotel and restore room
    for hotel in data["hotels"]:
        if hotel["id"] == booking["hotel_id"]:
            hotel["available_rooms"] += 1
            break
    
    # Mark booking as cancelled
    booking["status"] = "cancelled"
    booking["cancelled_at"] = datetime.now().isoformat()
    
    _save_hotels_data(data)
    
    return {
        "success": True,
        "message": f"Booking {booking_id} cancelled successfully"
    }


@tool(name="get_all_hotel_bookings", application_id="travel-planner")
def get_all_bookings() -> List[Dict[str, Any]]:
    data = _load_hotels_data()
    return data["bookings"]
