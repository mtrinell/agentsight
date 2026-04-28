"""Transfer and car rental tools with mock persistent state."""
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from ioa_observe.sdk.decorators import tool

DATA_DIR = Path(__file__).parent.parent.parent / "data"
TRANSFERS_FILE = DATA_DIR / "transfers.json"


def _load_transfers_data() -> Dict[str, Any]:
    """Load transfers data from JSON file."""
    with open(TRANSFERS_FILE, 'r') as f:
        return json.load(f)


def _save_transfers_data(data: Dict[str, Any]) -> None:
    """Save transfers data to JSON file."""
    with open(TRANSFERS_FILE, 'w') as f:
        json.dump(data, f, indent=2)


@tool(name="search_transfers", application_id="travel-planner")
def search_transfers(
    location: str,
    transfer_type: Optional[str] = None,
    from_location: Optional[str] = None,
    to_location: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Search for available transfers and car rentals.
    
    Args:
        location: City or area
        transfer_type: Type of transfer (car_rental, airport_transfer, etc.)
        from_location: Starting point (for transfers)
        to_location: Destination (for transfers)
    
    Returns:
        List of available transfer options
    """
    data = _load_transfers_data()
    
    results = []
    for transfer in data["transfers"]:
        # Match by location
        match = False
        if "location" in transfer and transfer["location"].lower() == location.lower():
            match = True
        if from_location and "from" in transfer and transfer["from"].lower() == from_location.lower():
            match = True
        
        if not match:
            continue
        
        # Filter by type if specified
        if transfer_type and transfer["type"] != transfer_type:
            continue
        
        # Check availability
        if isinstance(transfer.get("available"), bool):
            if not transfer["available"]:
                continue
        elif isinstance(transfer.get("available"), int):
            if transfer["available"] <= 0:
                continue
        
        results.append(transfer)
    
    return results


@tool(name="book_transfer", application_id="travel-planner")
def book_transfer(
    transfer_id: str,
    customer_name: str,
    pickup_date: str,
    pickup_time: Optional[str] = None,
    days: int = 1,
    email: str = "traveler@example.com"
) -> Dict[str, Any]:
    """
    Book a transfer or car rental.
    
    Args:
        transfer_id: ID of the transfer
        customer_name: Name of the customer
        pickup_date: Pickup date (YYYY-MM-DD)
        pickup_time: Pickup time (HH:MM, for transfers)
        days: Number of days (for car rentals)
        email: Contact email
    
    Returns:
        Booking confirmation details
    """
    data = _load_transfers_data()
    
    # Find the transfer
    transfer = None
    for t in data["transfers"]:
        if t["id"] == transfer_id:
            transfer = t
            break
    
    if not transfer:
        return {"error": f"Transfer {transfer_id} not found"}
    
    # Check availability
    if isinstance(transfer.get("available"), bool):
        if not transfer["available"]:
            return {"error": "Transfer not available"}
    elif isinstance(transfer.get("available"), int):
        if transfer["available"] <= 0:
            return {"error": "No vehicles available"}
    
    # Calculate price
    if transfer["type"] == "car_rental":
        total_price = transfer["price_per_day"] * days
    else:
        total_price = transfer["price"]
    
    # Create booking
    booking_id = f"BK-TR-{len(data['bookings']) + 1:04d}"
    booking = {
        "booking_id": booking_id,
        "transfer_id": transfer_id,
        "customer_name": customer_name,
        "pickup_date": pickup_date,
        "pickup_time": pickup_time,
        "days": days if transfer["type"] == "car_rental" else 1,
        "email": email,
        "total_price": total_price,
        "status": "confirmed",
        "booked_at": datetime.now().isoformat()
    }
    
    # Update availability
    if isinstance(transfer.get("available"), int):
        transfer["available"] -= 1
    
    # Add booking
    data["bookings"].append(booking)
    
    # Save changes
    _save_transfers_data(data)
    
    return {
        "success": True,
        "booking": booking,
        "transfer": transfer
    }


@tool(name="get_transfer_details", application_id="travel-planner")
def get_transfer_details(transfer_id: str) -> Optional[Dict[str, Any]]:
    """
    Get details of a specific transfer.
    
    Args:
        transfer_id: ID of the transfer
    
    Returns:
        Transfer details or None if not found
    """
    data = _load_transfers_data()
    
    for transfer in data["transfers"]:
        if transfer["id"] == transfer_id:
            return transfer
    
    return None


@tool(name="cancel_transfer", application_id="travel-planner")
def cancel_transfer(booking_id: str) -> Dict[str, Any]:
    """
    Cancel a transfer booking.
    
    Args:
        booking_id: ID of the booking to cancel
    
    Returns:
        Cancellation confirmation
    """
    data = _load_transfers_data()
    
    # Find booking
    booking = None
    for b in data["bookings"]:
        if b["booking_id"] == booking_id:
            booking = b
            break
    
    if not booking:
        return {"error": f"Booking {booking_id} not found"}
    
    # Find transfer and restore availability
    for transfer in data["transfers"]:
        if transfer["id"] == booking["transfer_id"]:
            if isinstance(transfer.get("available"), int):
                transfer["available"] += 1
            break
    
    # Mark booking as cancelled
    booking["status"] = "cancelled"
    booking["cancelled_at"] = datetime.now().isoformat()
    
    _save_transfers_data(data)
    
    return {
        "success": True,
        "message": f"Booking {booking_id} cancelled successfully"
    }


@tool(name="get_all_transfer_bookings", application_id="travel-planner")
def get_all_bookings() -> List[Dict[str, Any]]:
    """Get all transfer bookings."""
    data = _load_transfers_data()
    return data["bookings"]
