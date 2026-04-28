"""Restaurant reservation tools with mock persistent state."""
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from ioa_observe.sdk.decorators import tool

DATA_DIR = Path(__file__).parent.parent.parent / "data"
RESTAURANTS_FILE = DATA_DIR / "restaurants.json"


def _load_restaurants_data() -> Dict[str, Any]:
    """Load restaurants data from JSON file."""
    with open(RESTAURANTS_FILE, 'r') as f:
        return json.load(f)


def _save_restaurants_data(data: Dict[str, Any]) -> None:
    """Save restaurants data to JSON file."""
    with open(RESTAURANTS_FILE, 'w') as f:
        json.dump(data, f, indent=2)


@tool(name="search_restaurants", application_id="travel-planner")
def search_restaurants(
    location: str,
    cuisine: Optional[str] = None,
    date: Optional[str] = None,
    time: Optional[str] = None,
    min_rating: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Search for restaurants.
    
    Args:
        location: City or area
        cuisine: Type of cuisine (optional)
        date: Date for reservation (YYYY-MM-DD, optional)
        time: Time for reservation (HH:MM, optional)
        min_rating: Minimum rating
    
    Returns:
        List of available restaurants
    """
    data = _load_restaurants_data()
    
    results = []
    for restaurant in data["restaurants"]:
        # Match location and rating
        if (restaurant["location"].lower() == location.lower() and
            restaurant["rating"] >= min_rating):
            
            # Check cuisine if specified
            if cuisine and restaurant["cuisine"].lower() != cuisine.lower():
                continue
            
            # Check if time slot available
            if time and time not in restaurant["available_slots"]:
                continue
            
            results.append(restaurant)
    
    return results


@tool(name="book_restaurant", application_id="travel-planner")
def book_restaurant(
    restaurant_id: str,
    guest_name: str,
    date: str,
    time: str,
    party_size: int = 2,
    email: str = "traveler@example.com"
) -> Dict[str, Any]:
    """
    Book a restaurant reservation.
    
    Args:
        restaurant_id: ID of the restaurant
        guest_name: Name of the guest
        date: Reservation date (YYYY-MM-DD)
        time: Reservation time (HH:MM)
        party_size: Number of guests
        email: Contact email
    
    Returns:
        Reservation confirmation details
    """
    data = _load_restaurants_data()
    
    # Find the restaurant
    restaurant = None
    for r in data["restaurants"]:
        if r["id"] == restaurant_id:
            restaurant = r
            break
    
    if not restaurant:
        return {"error": f"Restaurant {restaurant_id} not found"}
    
    if time not in restaurant["available_slots"]:
        return {"error": f"Time slot {time} not available"}
    
    # Create reservation
    reservation_id = f"BK-RS-{len(data['reservations']) + 1:04d}"
    reservation = {
        "reservation_id": reservation_id,
        "restaurant_id": restaurant_id,
        "guest_name": guest_name,
        "date": date,
        "time": time,
        "party_size": party_size,
        "email": email,
        "status": "confirmed",
        "booked_at": datetime.now().isoformat()
    }
    
    # Remove the time slot from availability
    restaurant["available_slots"].remove(time)
    
    # Add reservation
    data["reservations"].append(reservation)
    
    # Save changes
    _save_restaurants_data(data)
    
    return {
        "success": True,
        "reservation": reservation,
        "restaurant": restaurant
    }


@tool(name="get_reservation_details", application_id="travel-planner")
def get_reservation_details(reservation_id: str) -> Optional[Dict[str, Any]]:
    """
    Get details of a specific reservation.
    
    Args:
        reservation_id: ID of the reservation
    
    Returns:
        Reservation details or None if not found
    """
    data = _load_restaurants_data()
    
    for reservation in data["reservations"]:
        if reservation["reservation_id"] == reservation_id:
            return reservation
    
    return None


@tool(name="cancel_reservation", application_id="travel-planner")
def cancel_reservation(reservation_id: str) -> Dict[str, Any]:
    """
    Cancel a restaurant reservation.
    
    Args:
        reservation_id: ID of the reservation to cancel
    
    Returns:
        Cancellation confirmation
    """
    data = _load_restaurants_data()
    
    # Find reservation
    reservation = None
    for r in data["reservations"]:
        if r["reservation_id"] == reservation_id:
            reservation = r
            break
    
    if not reservation:
        return {"error": f"Reservation {reservation_id} not found"}
    
    # Find restaurant and restore time slot
    for restaurant in data["restaurants"]:
        if restaurant["id"] == reservation["restaurant_id"]:
            restaurant["available_slots"].append(reservation["time"])
            restaurant["available_slots"].sort()
            break
    
    # Mark reservation as cancelled
    reservation["status"] = "cancelled"
    reservation["cancelled_at"] = datetime.now().isoformat()
    
    _save_restaurants_data(data)
    
    return {
        "success": True,
        "message": f"Reservation {reservation_id} cancelled successfully"
    }


@tool(name="get_all_reservations", application_id="travel-planner")
def get_all_reservations() -> List[Dict[str, Any]]:
    """Get all restaurant reservations."""
    data = _load_restaurants_data()
    return data["reservations"]
