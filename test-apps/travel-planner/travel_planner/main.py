"""
Travel Planner Agent - Main entry point.
"""
import os
from .server_sdk import start_server
from .logging_utils import init_observe


def main():
    """Main entry point for the travel planner agent."""
    init_observe("travel-planner")

    # Get configuration from environment
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8002"))

    # Start the A2A SDK server
    start_server(host=host, port=port)


if __name__ == "__main__":
    main()
