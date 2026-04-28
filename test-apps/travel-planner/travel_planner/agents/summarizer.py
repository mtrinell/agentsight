"""Summarizer agent - creates final itinerary."""
from datetime import datetime
from typing import Dict, Any

from ioa_observe.sdk.decorators import agent

from ..llm_client import LLMClient
from .state import TravelPlannerState


class SummarizerAgent:
    """
    Summarizer agent that creates the final travel itinerary.
    """
    
    def __init__(self, llm_client: LLMClient):
        self.name = "summarizer"
        self.llm_client = llm_client
    
    @agent(name="summarizer-agent", description="Creates the final travel itinerary from all bookings")
    def __call__(self, state: TravelPlannerState) -> Dict[str, Any]:
        """Create final itinerary from all bookings."""
        # Gather all bookings
        flight_bookings = state.get("flight_bookings", [])
        hotel_bookings = state.get("hotel_bookings", [])
        restaurant_reservations = state.get("restaurant_reservations", [])
        transfer_bookings = state.get("transfer_bookings", [])
        
        # Calculate total cost
        total_cost = 0.0
        
        for booking in flight_bookings:
            total_cost += booking.get("total_price", 0)
        
        for booking in hotel_bookings:
            total_cost += booking.get("total_price", 0)
        
        for booking in transfer_bookings:
            total_cost += booking.get("total_price", 0)
        
        # Create itinerary summary
        itinerary_parts = ["# Travel Itinerary\n"]
        
        # Add flights
        if flight_bookings:
            itinerary_parts.append("## Flights")
            for booking in flight_bookings:
                # Parse dates for better formatting
                departure = datetime.fromisoformat(booking['departure'])
                arrival = datetime.fromisoformat(booking['arrival'])
                checkin = datetime.fromisoformat(booking['checkin_time'])
                
                itinerary_parts.append(f"- **{booking['airline']}** - Flight {booking['flight_id']}")
                itinerary_parts.append(f"  Route: {booking['from']} → {booking['to']}")
                itinerary_parts.append(f"  Departure: {departure.strftime('%B %d, %Y at %H:%M')}")
                itinerary_parts.append(f"  Arrival: {arrival.strftime('%B %d, %Y at %H:%M')}")
                itinerary_parts.append(f"  **Check-in: {checkin.strftime('%B %d, %Y at %H:%M')}**")
                itinerary_parts.append(f"  Booking ID: {booking['booking_id']}")
                itinerary_parts.append(f"  Passengers: {booking['passengers']}")
                itinerary_parts.append(f"  Total: ${booking['total_price']:.2f}\n")
        
        # Add hotels
        if hotel_bookings:
            itinerary_parts.append("## Hotel")
            for booking in hotel_bookings:
                itinerary_parts.append(f"- Booking ID: {booking['booking_id']}")
                itinerary_parts.append(f"  Hotel ID: {booking['hotel_id']}")
                itinerary_parts.append(f"  Check-in: {booking['check_in']}")
                itinerary_parts.append(f"  Check-out: {booking['check_out']}")
                itinerary_parts.append(f"  Nights: {booking['nights']}")
                itinerary_parts.append(f"  Total: ${booking['total_price']:.2f}\n")
        
        # Add restaurants
        if restaurant_reservations:
            itinerary_parts.append("## Restaurant Reservations")
            for reservation in restaurant_reservations:
                itinerary_parts.append(f"- Reservation ID: {reservation['reservation_id']}")
                itinerary_parts.append(f"  Restaurant ID: {reservation['restaurant_id']}")
                itinerary_parts.append(f"  Date: {reservation['date']}")
                itinerary_parts.append(f"  Time: {reservation['time']}")
                itinerary_parts.append(f"  Party Size: {reservation['party_size']}\n")
        
        # Add transfers
        if transfer_bookings:
            itinerary_parts.append("## Transfers")
            for booking in transfer_bookings:
                itinerary_parts.append(f"- Booking ID: {booking['booking_id']}")
                itinerary_parts.append(f"  Transfer ID: {booking['transfer_id']}")
                itinerary_parts.append(f"  Pickup Date: {booking['pickup_date']}")
                if booking.get('pickup_time'):
                    itinerary_parts.append(f"  Pickup Time: {booking['pickup_time']}")
                itinerary_parts.append(f"  Total: ${booking['total_price']:.2f}\n")
        
        # Add total cost
        itinerary_parts.append(f"## Total Cost: ${total_cost:.2f}")

        # Report any booking failures so users know what was not arranged
        errors = state.get("errors", [])
        booking_errors = [e for e in errors if "failed" in e.lower() or "not found" in e.lower() or "no " in e.lower()]
        if booking_errors:
            itinerary_parts.append("\n## ⚠️ Booking Issues — Action Required")
            itinerary_parts.append(
                "The following components could **not** be booked automatically. "
                "Please arrange these manually before your trip:\n"
            )
            for err in booking_errors:
                itinerary_parts.append(f"- {err}")

        itinerary = "\n".join(itinerary_parts)
        
        # Use LLM to enhance the itinerary
        system_prompt = """You are a travel planning assistant.
        Review the travel itinerary and add helpful tips and recommendations.
        Format your response as a well-structured, enhanced itinerary.
        IMPORTANT: If the itinerary contains a '⚠️ Booking Issues' section, preserve it
        verbatim at the end of your response — do not remove or reword it."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Enhance this itinerary:\n\n{itinerary}"}
        ]

        response = self.llm_client.chat_completion(
            messages=messages,
            agent_name=self.name,
            metadata={"step": "create_itinerary"}
        )

        enhanced_itinerary = self.llm_client.get_response_content(response)

        return {
            "itinerary": enhanced_itinerary,
            "total_cost": total_cost,
            "current_step": "end",
            "completed_steps": state.get("completed_steps", []) + ["summarizer"]
        }
