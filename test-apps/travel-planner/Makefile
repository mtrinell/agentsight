.PHONY: help install install-uv run run-uv test test-sdk docker-build docker-run docker-run-proxy docker-stop docker-stop-proxy clean

LITELLM_CONFIG_PATH ?= ./litellm_config.yaml
# Base URL of a local LiteLLM proxy (used by litellm_config_proxy.yaml).
# Docker targets automatically override this to host.docker.internal.
LITELLM_PROXY_BASE_URL ?= http://localhost:4000

help:
	@echo "Travel Planner - Available commands:"
	@echo "  make install-uv   - Install dependencies with uv (recommended)"
	@echo "  make install      - Install dependencies with pip"
	@echo "  make run-mcp      - Run the MCP tool server (port 8001)"
	@echo "  make run-uv       - Run the A2A agent service with uv"
	@echo "  make run          - Run the A2A agent service locally"
	@echo "  make test-sdk     - Run A2A SDK test client (recommended)"
	@echo "  make test         - Run legacy test client"
	@echo "  make docker-build       - Build Docker image"
	@echo "  make docker-run         - Run with Docker Compose (plain)"
	@echo "  make docker-run-proxy   - Run with Docker Compose + llm-derailator proxy"
	@echo "  make docker-stop        - Stop Docker containers"
	@echo "  make docker-stop-proxy  - Stop proxy Docker containers"
	@echo "  make clean        - Clean up generated files"

install-uv:
	uv pip install -e .

install:
	pip install -e .

run-mcp:
	uv run python -m travel_planner.tools.server --http --host 127.0.0.1 --port 8001

run-uv:
	LITELLM_CONFIG_PATH=$(LITELLM_CONFIG_PATH) LITELLM_PROXY_BASE_URL=$(LITELLM_PROXY_BASE_URL) uv run python -m travel_planner.main

run:
	LITELLM_CONFIG_PATH=$(LITELLM_CONFIG_PATH) LITELLM_PROXY_BASE_URL=$(LITELLM_PROXY_BASE_URL) python -m travel_planner.main

test-sdk:
	uv run test_a2a_sdk_client.py

test-derailment:
	uv run test_derailment.py

test:
	python test_a2a_client.py


docker-build:
	docker-compose build

docker-run:
	LITELLM_CONFIG_PATH=$(LITELLM_CONFIG_PATH) LITELLM_PROXY_BASE_URL=http://host.docker.internal:4000 docker-compose up

docker-run-proxy:
	docker-compose -f docker-compose-proxy.yml up

docker-stop:
	docker-compose down

docker-stop-proxy:
	docker-compose -f docker-compose-proxy.yml down

clean:
	rm -rf __pycache__
	rm -rf travel_planner/__pycache__
	rm -rf travel_planner/**/__pycache__
	rm -rf *.egg-info
	rm -rf build dist
	rm -rf otel/data/otel-traces.json

.env:
	cp .env.example .env
	@echo "Created .env file - please update with your configuration"
