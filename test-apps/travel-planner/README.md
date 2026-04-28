# Travel Planner Agent

A multi-agent travel planning system using **LangGraph**, **A2A Protocol**, and **MCP** for complete trip booking with human-in-the-loop workflow.

## Overview

This agent plans complete travel itineraries including flights, hotels, restaurants, and transfers using:
- **LangGraph (v0.2.0+)**: Multi-agent workflow orchestration
- **A2A Protocol**: Standardized agent-to-agent communication via [a2a-sdk](https://github.com/a2aproject/a2a-sdk-py)
- **MCP (Model Context Protocol)**: Agent-to-tool communication (structure ready)
- **LiteLLM**: LLM provider integration (placeholder)

## Architecture

### Workflow

```
User Request → Orchestrator (parse) → Flight Agent → Hotel Agent 
→ Restaurant Agent → Transfer Agent → Summarizer → Final Itinerary
```

**Human-in-the-Loop Design** (ready to implement):
- Each agent can present options and wait for user approval
- User can reject options and request alternatives
- Skip optional bookings (restaurants, transfers)
- Orchestrator asks for missing required information

### Agents (LangGraph Nodes)

1. **Orchestrator**: Parses travel requirements (origin, destination, dates, travelers, budget)
2. **Flight Agent**: Searches flights, books approved options
3. **Hotel Agent**: Searches hotels, books reservations
4. **Restaurant Agent**: Searches restaurants, makes reservations
5. **Transfer Agent**: Searches airport/hotel transfers
6. **Summarizer**: Creates final itinerary with total cost

### Tools (Mock Persistent State)

Each agent uses MCP-wrapped tools with JSON file storage:
- **Flight**: search_flights, book_flight, get_flight_details, cancel_flight
- **Hotel**: search_hotels, book_hotel, get_hotel_details, cancel_hotel
- **Restaurant**: search_restaurants, book_restaurant, cancel_reservation
- **Transfer**: search_transfers, book_transfer, cancel_transfer

### A2A Protocol Implementation

**Server** ([server_sdk.py](travel_planner/server_sdk.py)):
- Agent card at `/.well-known/agent-card.json`
- `sendMessage`: Synchronous task execution
- `sendMessageStream`: Streaming with Server-Sent Events (SSE)
- Task states: submitted → working → completed
- Streams progress updates for each workflow node
- Returns final itinerary as artifact

**Client** ([test_a2a_sdk_client.py](test_a2a_sdk_client.py)):
- Discovers agent via agent card
- Sends messages synchronously or with streaming
- Handles events: Task, TaskStatusUpdateEvent, TaskArtifactUpdateEvent

## Quick Start

### Using Docker (Recommended)

```bash
# Build and start
docker-compose up --build

# Test the agent
python test_a2a_sdk_client.py
```

### Local Development

```bash
# Install with uv (recommended)
uv pip install -e .

# Or with pip
pip install -e .

# Run server
python -m travel_planner.main

# Test (in another terminal)
python test_a2a_sdk_client.py
```

## Example Usage

```python
# Request via A2A Protocol
message = "Plan a trip to London from New York for March 15-22, 2 travelers, budget $3000"

# Response includes:
# - Progress updates: "Analyzing...", "Searching for flights...", etc.
# - Final artifact with complete itinerary:
#   * Flights: SkyAir FL001, Departs March 15, 2026 at 10:00, Check-in: 07:00
#   * Hotel: 7 nights, $700
#   * Total: $1550
```

## Project Structure

```
travel_planner/
├── agents/              # LangGraph agent implementations
│   ├── orchestrator.py  # Entry point, parses requests
│   ├── flight_agent.py  # Flight search & booking
│   ├── hotel_agent.py   # Hotel search & booking
│   ├── restaurant_agent.py
│   ├── transfer_agent.py
│   ├── summarizer.py    # Creates final itinerary
│   └── state.py         # Shared workflow state
├── tools/               # MCP-wrapped tools
│   ├── flight_tools.py  # Mock flight booking API
│   ├── hotel_tools.py   # Mock hotel booking API
│   ├── restaurant_tools.py
│   └── transfer_tools.py
├── workflow.py          # LangGraph workflow definition
├── server_sdk.py        # A2A server (AgentExecutor)
├── llm_client.py        # LiteLLM wrapper (placeholder)
└── mcp_wrapper.py       # MCP tool wrapper (structure ready)

data/                    # Mock persistent state (JSON files)
├── flights.json
├── hotels.json
├── restaurants.json
└── transfers.json
```

## Current Status

✅ **Completed:**
- LangGraph workflow with 6 agents
- A2A SDK server with streaming support
- Mock tools with JSON persistent state
- Agent card endpoint
- Synchronous and streaming message APIs
- Progress updates during workflow execution
- Final itinerary generation with detailed booking info
- Test client with all event types

⚠️ **Designed, Not Implemented:**
- Human-in-the-loop interactive workflow (architecture ready)
- Actual LLM integration (wrapper exists, using placeholders)
- Real MCP server communication (structure ready)
- Logging (needs integration with Observe SDK)

## Configuration

Edit `.env` (copy from `.env.example`):
```bash
LITELLM_API_KEY=your-api-key
LITELLM_MODEL=gpt-4
LOG_LEVEL=INFO
```

## Reference

- [A2A Protocol Specification](https://a2a-protocol.org/latest/)
- [a2a-sdk Documentation](https://github.com/a2aproject/a2a-sdk-py)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [MCP Protocol](https://modelcontextprotocol.io/)
