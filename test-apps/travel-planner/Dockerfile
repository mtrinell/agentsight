FROM python:3.12-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install dependencies using lockfile for reproducible builds
COPY pyproject.toml uv.lock ./
COPY travel_planner/ ./travel_planner/
COPY data/ ./data/
RUN uv sync --frozen --no-dev

# Expose port for A2A interface
EXPOSE 8002

CMD ["uv", "run", "python", "-m", "travel_planner.main"]
