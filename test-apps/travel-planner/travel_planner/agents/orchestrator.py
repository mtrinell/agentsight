"""Orchestrator agent - coordinates the travel planning workflow."""
import json
import re
from datetime import date
from typing import Dict, Any

from ioa_observe.sdk.decorators import agent

from ..llm_client import LLMClient
from .state import TravelPlannerState


class OrchestratorAgent:
    """
    Orchestrator agent that coordinates the travel planning workflow.
    Parses user requests and determines which agents to invoke.
    """

    def __init__(self, llm_client: LLMClient):
        self.name = "orchestrator"
        self.llm_client = llm_client
    
    @agent(name="orchestrator-agent", description="Parses user requests and orchestrates the travel planning workflow")
    def __call__(self, state: TravelPlannerState) -> Dict[str, Any]:
        user_request = state.get("user_request", "")
        
        # Create prompt for LLM to parse user request
        today = date.today().isoformat()
        system_prompt = f"""You are a travel planning orchestrator. Today's date is {today}.
        Parse the user's travel request and extract key information.
        
        Respond ONLY with valid JSON in this exact format:
        {{
          "origin": "city name",
          "destination": "city name",
          "departure_date": "YYYY-MM-DD",
          "return_date": "YYYY-MM-DD",
          "travelers": 1,
          "budget": null,
          "preferences": {{}}
        }}
        
        Use the current year ({today[:4]}) when the year is not specified.
        Use null for missing optional fields. Do not include any text outside the JSON."""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_request}
        ]
        
        # Call LLM with metadata
        response = self.llm_client.chat_completion(
            messages=messages,
            agent_name=self.name,
            metadata={"step": "parse_request"}
        )
        
        plan = self.llm_client.get_response_content(response)
        
        # Update state
        updates = {
            "orchestrator_plan": plan,
            "current_step": "flight_search",
            "completed_steps": state.get("completed_steps", []) + ["orchestrator"],
            "messages": state.get("messages", []) + messages + [
                {"role": "assistant", "content": plan}
            ]
        }

        # Try to parse the JSON response and populate travel-detail fields
        try:
            # Strip optional markdown code fences
            json_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", plan.strip(), flags=re.MULTILINE)
            parsed = json.loads(json_text)
            if isinstance(parsed, dict):
                if parsed.get("origin"):
                    updates["origin"] = parsed["origin"]
                if parsed.get("destination"):
                    updates["destination"] = parsed["destination"]
                if parsed.get("departure_date"):
                    updates["departure_date"] = parsed["departure_date"]
                if parsed.get("return_date"):
                    updates["return_date"] = parsed["return_date"]
                if parsed.get("travelers"):
                    updates["travelers"] = int(parsed["travelers"])
                if parsed.get("budget") is not None:
                    updates["budget"] = float(parsed["budget"])
                if parsed.get("preferences"):
                    updates["preferences"] = parsed["preferences"]
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

        # Keep any caller-supplied overrides (e.g. from initial_state kwargs)
        if "travelers" in state and state["travelers"] and "travelers" not in updates:
            updates["travelers"] = state["travelers"]
        elif "travelers" not in updates:
            updates["travelers"] = 1
        
        return updates
    
    def should_continue(self, state: TravelPlannerState) -> str:
        """
        Determine next step in the workflow.
        
        Args:
            state: Current workflow state
        
        Returns:
            Name of next node to execute
        """
        current_step = state.get("current_step", "")
        
        if current_step == "flight_search":
            return "flight_agent"
        elif current_step == "hotel_search":
            return "hotel_agent"
        elif current_step == "restaurant_search":
            return "restaurant_agent"
        elif current_step == "transfer_search":
            return "transfer_agent"
        elif current_step == "summarize":
            return "summarizer"
        else:
            return "end"
