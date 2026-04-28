"""
LangGraph workflow definition for travel planner.
"""
from ioa_observe.sdk.decorators import graph as observe_graph
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from .agents import (
    TravelPlannerState,
    OrchestratorAgent,
    FlightAgent,
    HotelAgent,
    RestaurantAgent,
    TransferAgent,
    SummarizerAgent,
)
from .agents.hitl_agents import (
    flight_agent_hitl,
    hotel_agent_hitl,
    restaurant_agent_hitl,
    transfer_agent_hitl,
)
from .llm_client import LLMClient
from .config import load_config


@observe_graph(name="travel-planner-workflow", application_id="travel-planner")
def create_travel_planner_graph(llm_client: LLMClient = None):
    """
    Create the LangGraph workflow for travel planning.
    
    Args:
        llm_client: LLM client instance
    
    Returns:
        Compiled LangGraph workflow
    """
    if llm_client is None:
        config = load_config()
        llm_client = LLMClient(
            config_path=config.llm.config_path,
            llm_config=config.llm
        )
    
    # Initialize agents
    orchestrator = OrchestratorAgent(llm_client)
    flight_agent = FlightAgent(llm_client)
    hotel_agent = HotelAgent(llm_client)
    restaurant_agent = RestaurantAgent(llm_client)
    transfer_agent = TransferAgent(llm_client)
    summarizer = SummarizerAgent(llm_client)
    
    # Create graph
    workflow = StateGraph(TravelPlannerState)
    
    # Add nodes
    workflow.add_node("orchestrator", orchestrator)
    workflow.add_node("flight_agent", flight_agent)
    workflow.add_node("hotel_agent", hotel_agent)
    workflow.add_node("restaurant_agent", restaurant_agent)
    workflow.add_node("transfer_agent", transfer_agent)
    workflow.add_node("summarizer", summarizer)
    
    # Set entry point
    workflow.add_edge(START, "orchestrator")
    
    # Add edges (linear workflow)
    workflow.add_edge("orchestrator", "flight_agent")
    workflow.add_edge("flight_agent", "hotel_agent")
    workflow.add_edge("hotel_agent", "restaurant_agent")
    workflow.add_edge("restaurant_agent", "transfer_agent")
    workflow.add_edge("transfer_agent", "summarizer")
    workflow.add_edge("summarizer", END)
    
    # Compile and return
    return workflow.compile()


# ---------------------------------------------------------------------------
# HITL graph (uses interrupt-based agents + MemorySaver checkpointer)
# ---------------------------------------------------------------------------

_hitl_graph = None
_hitl_lock = None  # will be set lazily


def _make_llm_client() -> LLMClient:
    config = load_config()
    return LLMClient(config_path=config.llm.config_path, llm_config=config.llm)


def create_hitl_graph(llm_client: LLMClient = None, checkpointer=None):
    """Create a HITL-enabled LangGraph workflow.

    The HITL agents call ``interrupt()`` to pause for user approval at each
    booking step.  A ``MemorySaver`` checkpointer is required so that state
    is preserved between the initial request and each user reply.
    """
    if llm_client is None:
        llm_client = _make_llm_client()
    if checkpointer is None:
        checkpointer = MemorySaver()

    orchestrator = OrchestratorAgent(llm_client)
    summarizer = SummarizerAgent(llm_client)

    workflow = StateGraph(TravelPlannerState)
    workflow.add_node("orchestrator", orchestrator)
    workflow.add_node("flight_agent", flight_agent_hitl)
    workflow.add_node("hotel_agent", hotel_agent_hitl)
    workflow.add_node("restaurant_agent", restaurant_agent_hitl)
    workflow.add_node("transfer_agent", transfer_agent_hitl)
    workflow.add_node("summarizer", summarizer)

    workflow.add_edge(START, "orchestrator")
    workflow.add_edge("orchestrator", "flight_agent")
    workflow.add_edge("flight_agent", "hotel_agent")
    workflow.add_edge("hotel_agent", "restaurant_agent")
    workflow.add_edge("restaurant_agent", "transfer_agent")
    workflow.add_edge("transfer_agent", "summarizer")
    workflow.add_edge("summarizer", END)

    return workflow.compile(checkpointer=checkpointer)


def get_hitl_graph():
    """Return the module-level HITL graph singleton (created once per process)."""
    global _hitl_graph
    if _hitl_graph is None:
        _hitl_graph = create_hitl_graph()
    return _hitl_graph


async def stream_travel_planner_hitl(
    user_request: str,
    context_id: str,
    resume_value: str | None = None,
    **kwargs,
):
    """Stream a HITL travel-planning session.

    On the first call (``resume_value=None``) the graph starts fresh.
    On subsequent calls the graph is resumed by passing ``Command(resume=resume_value)``.

    Yields dicts with keys ``is_task_complete``, ``require_user_input``, ``content``.
    """
    graph = get_hitl_graph()
    config = {"configurable": {"thread_id": context_id}}

    if resume_value is not None:
        inputs = Command(resume=resume_value)
    else:
        inputs = {
            "user_request": user_request,
            "hitl_mode": True,
            "messages": [],
            "flight_bookings": [],
            "hotel_bookings": [],
            "restaurant_reservations": [],
            "transfer_bookings": [],
            "completed_steps": [],
            "errors": [],
            "total_cost": 0.0,
            **kwargs,
        }

    node_messages = {
        "orchestrator": "Analyzing your travel request...",
        "flight_agent": "Searching for flights...",
        "hotel_agent": "Searching for hotels...",
        "restaurant_agent": "Searching for restaurant options...",
        "transfer_agent": "Searching for transfers...",
        "summarizer": "Creating your itinerary...",
    }

    final_state: dict = {}
    for event in graph.stream(inputs, config=config, stream_mode="updates"):
        if "__interrupt__" in event:
            # Graph paused – present options to the user
            interrupt_data = event["__interrupt__"][0].value
            yield {
                "is_task_complete": False,
                "require_user_input": True,
                "content": interrupt_data.get("message", "Please make a selection."),
            }
            return  # Stop streaming; caller will resume with next user message

        for node_name, node_output in event.items():
            if isinstance(node_output, dict):
                final_state.update(node_output)
            if node_name in node_messages:
                yield {
                    "is_task_complete": False,
                    "require_user_input": False,
                    "content": node_messages[node_name],
                }

    # Workflow ran to completion (no more interrupts)
    itinerary = final_state.get("itinerary", "No itinerary generated")
    total_cost = final_state.get("total_cost", 0.0)
    yield {
        "is_task_complete": True,
        "require_user_input": False,
        "content": f"{itinerary}\n\nTotal Cost: ${total_cost:.2f}",
    }


def run_travel_planner(user_request: str, **kwargs):
    """
    Run the travel planner with a user request.
    
    Args:
        user_request: User's travel planning request
        **kwargs: Additional state parameters
    
    Returns:
        Final state with itinerary
    """
    # Create the graph
    graph = create_travel_planner_graph()
    
    # Initialize state
    initial_state = {
        "user_request": user_request,
        "messages": [],
        "flight_bookings": [],
        "hotel_bookings": [],
        "restaurant_reservations": [],
        "transfer_bookings": [],
        "completed_steps": [],
        "errors": [],
        "total_cost": 0.0,
        **kwargs
    }
    
    # Run the workflow
    final_state = graph.invoke(initial_state)
    
    return final_state


async def stream_travel_planner(user_request: str, context_id: str = None, **kwargs):
    """
    Stream the travel planner execution with progress updates.
    
    Args:
        user_request: User's travel planning request
        context_id: Context ID for the conversation
        **kwargs: Additional state parameters
    
    Yields:
        Dictionary with is_task_complete, require_user_input, and content
    """
    # Create the graph
    graph = create_travel_planner_graph()
    
    # Initialize state
    initial_state = {
        "user_request": user_request,
        "messages": [],
        "flight_bookings": [],
        "hotel_bookings": [],
        "restaurant_reservations": [],
        "transfer_bookings": [],
        "completed_steps": [],
        "errors": [],
        "total_cost": 0.0,
        **kwargs
    }
    
    # Node to user-friendly message mapping
    node_messages = {
        "orchestrator": "Analyzing travel request...",
        "flight_agent": "Searching for flights...",
        "hotel_agent": "Finding hotels...",
        "restaurant_agent": "Looking for restaurants...",
        "transfer_agent": "Arranging transfers...",
        "summarizer": "Creating your itinerary...",
    }
    
    # Stream the workflow execution, accumulating state to avoid a second invoke
    final_state: dict = dict(initial_state)
    for event in graph.stream(initial_state, stream_mode="updates"):
        for node_name, node_output in event.items():
            if isinstance(node_output, dict):
                final_state.update(node_output)
            if node_name in node_messages:
                yield {
                    'is_task_complete': False,
                    'require_user_input': False,
                    'content': node_messages[node_name],
                }

    # Use accumulated state – no second graph.invoke() needed
    itinerary = final_state.get("itinerary", "No itinerary generated")
    total_cost = final_state.get("total_cost", 0.0)
    
    yield {
        'is_task_complete': True,
        'require_user_input': False,
        'content': f"{itinerary}\n\nTotal Cost: ${total_cost:.2f}",
    }
