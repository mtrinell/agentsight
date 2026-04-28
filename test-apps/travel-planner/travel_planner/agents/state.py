"""
State definition for the travel planner graph.
"""
from typing import TypedDict, List, Dict, Any, Optional


class TravelPlannerState(TypedDict):
    """State for the travel planner workflow."""
    
    # User input
    user_request: str
    
    # Parsed travel details
    destination: Optional[str]
    origin: Optional[str]
    departure_date: Optional[str]
    return_date: Optional[str]
    travelers: int
    budget: Optional[float]
    preferences: Dict[str, Any]
    
    # Messages and conversation history
    messages: List[Dict[str, str]]
    
    # Bookings made
    flight_bookings: List[Dict[str, Any]]
    hotel_bookings: List[Dict[str, Any]]
    restaurant_reservations: List[Dict[str, Any]]
    transfer_bookings: List[Dict[str, Any]]
    
    # Agent outputs
    orchestrator_plan: Optional[str]
    flight_search_results: List[Dict[str, Any]]
    hotel_search_results: List[Dict[str, Any]]
    restaurant_search_results: List[Dict[str, Any]]
    transfer_search_results: List[Dict[str, Any]]
    
    # Final itinerary
    itinerary: Optional[str]
    total_cost: float
    
    # Workflow control
    current_step: str
    completed_steps: List[str]
    errors: List[str]

    # Human-in-the-loop mode
    hitl_mode: Optional[bool]
