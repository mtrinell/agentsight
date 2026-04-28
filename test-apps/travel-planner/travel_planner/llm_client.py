"""
LLM client wrapper for LiteLLM with metadata support.
"""
import os
import litellm
from litellm import Router
from typing import Any, Optional
import yaml


class LLMClient:
    """
    Wrapper for LiteLLM calls with Router-based model routing.
    """

    def __init__(
        self,
        config_path: str = "./litellm_config.yaml",
        llm_config: Optional[Any] = None
    ):
        """
        Initialize LLM client with Router from config file.

        Args:
            config_path: Path to litellm_config.yaml
            llm_config: LLMConfig object with temperature/max_tokens defaults
        """
        self.config_path = config_path
        self.llm_config = llm_config

        # Initialize LiteLLM Router with config file
        self.router = Router(
            model_list=self._load_config()
        )

        # Set verbose mode for debugging (can be toggled via env var)
        litellm.set_verbose = os.getenv("LITELLM_VERBOSE", "false").lower() == "true"

    def _load_config(self) -> list[dict[str, Any]]:
        """Load model list from YAML config file."""
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(
                f"LiteLLM config file not found: {self.config_path}. "
                "Please create litellm_config.yaml in the project root."
            )

        with open(self.config_path) as f:
            config = yaml.safe_load(f)

        return config.get('model_list', [])

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        agent_name: str,
        metadata: Optional[dict[str, Any]] = None,
        temperature: float | None = None,
        max_tokens: Optional[int] = None
    ) -> dict[str, Any]:
        """
        Make real LiteLLM chat completion request using Router.

        Args:
            messages: List of message dictionaries
            agent_name: Name of the agent making the request
            metadata: Additional metadata attributes
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response

        Returns:
            LLM response
        """
        # Map agent name to model name from config
        # Agent names: orchestrator, flight_agent, hotel_agent, etc.
        model_name = agent_name if agent_name else "default"

        # Use config defaults if not specified
        if temperature is None and self.llm_config:
            temperature = self.llm_config.temperature
        if max_tokens is None and self.llm_config:
            max_tokens = self.llm_config.max_tokens

        # Prepare metadata for observability
        call_metadata = {
            "agent": agent_name,
            "model_name": model_name,
            **(metadata or {})
        }

        try:
            # Real LiteLLM Router call
            # Router automatically selects the right deployment from config
            response = self.router.completion(
                model=model_name,
                messages=messages,
                metadata=call_metadata,
                temperature=temperature or 0.7,
                max_tokens=max_tokens
            )

            # LiteLLM returns OpenAI-compatible response format
            return response.model_dump() if hasattr(response, 'model_dump') else dict(response)

        except litellm.exceptions.NotFoundError:
            # Model name not found in config - fall back to default
            print(f"[LLM Warning] Model '{model_name}' not found in config, using 'default'")
            response = self.router.completion(
                model="default",
                messages=messages,
                metadata=call_metadata,
                temperature=temperature or 0.7,
                max_tokens=max_tokens
            )
            return response.model_dump() if hasattr(response, 'model_dump') else dict(response)

        except Exception as e:
            # Log error and re-raise with context
            print(f"[LLM Error] Agent: {agent_name}, Model: {model_name}")
            print(f"[LLM Error] {e!s}")
            raise

    def get_response_content(self, response: dict[str, Any]) -> str:
        """
        Extract content from LLM response.

        Args:
            response: LLM response dictionary

        Returns:
            Response content string
        """
        return response["choices"][0]["message"]["content"]
