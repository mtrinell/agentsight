"""
Logging / observability utilities.
Initialises ioa_observe to export traces via OTLP HTTP to the OTel Collector.
The collector writes them to ./otel/data/otel-traces.json on the host.
Set OTLP_HTTP_ENDPOINT=http://otel-collector:4318 (done via docker-compose).
"""
import logging
import os

from ioa_observe.sdk import Observe

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

_log = logging.getLogger("travel_planner")


def init_observe(service_name: str = "travel-planner") -> None:
    """Initialise the Observe SDK.

    Reads OTLP_HTTP_ENDPOINT from the environment and forwards all spans to
    the OTel Collector, which writes them to a file.
    When the variable is unset the SDK is disabled and nothing is sent.
    """
    otlp_endpoint = os.getenv("OTLP_HTTP_ENDPOINT", "").rstrip("/")
    if not otlp_endpoint:
        _log.warning("OTLP_HTTP_ENDPOINT not set – Observe SDK disabled, no traces will be collected")
        return

    Observe.init(
        service_name,
        api_endpoint=otlp_endpoint,
        enabled=True,
        telemetry_enabled=False,
    )
    _log.info("Observe SDK initialised (service=%s, otlp=%s)", service_name, otlp_endpoint)
