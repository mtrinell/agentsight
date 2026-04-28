"""LiteLLM router for multi-agent model routing."""

import inspect
import os
import types
import yaml
from pathlib import Path
from typing import Any, Callable, Union, get_args, get_origin, get_type_hints

import litellm
from litellm import Router


# Module-level router instance (initialized lazily)
_router: Router | None = None


def _get_config_path() -> Path:
    """Get the path to the LiteLLM config file."""
    return Path(os.getenv("LITELLM_CONFIG_PATH", "./litellm_config.yaml"))


def _load_config() -> dict:
    """Load LiteLLM configuration from YAML file."""
    config_path = _get_config_path()
    if not config_path.exists():
        raise FileNotFoundError(
            f"LiteLLM config file not found: {config_path}. "
            "Please set LITELLM_CONFIG_PATH or create litellm_config.yaml in the project root."
        )
    with open(config_path) as f:
        return yaml.safe_load(f)


def _get_router() -> Router:
    """Get or create the LiteLLM Router instance (singleton)."""
    global _router
    if _router is None:
        config = _load_config()
        _router = Router(model_list=config.get("model_list", []))
        litellm.set_verbose = os.getenv("LITELLM_VERBOSE", "false").lower() == "true"
    return _router


def _python_type_to_json_schema(annotation: Any) -> dict[str, Any]:
    """Convert a Python type annotation to a minimal JSON Schema."""
    if annotation is inspect._empty:
        return {"type": "string"}

    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin is None:
        if annotation is str:
            return {"type": "string"}
        if annotation is int:
            return {"type": "integer"}
        if annotation is float:
            return {"type": "number"}
        if annotation is bool:
            return {"type": "boolean"}
        if annotation is dict:
            return {"type": "object"}
        if annotation is list:
            return {"type": "array", "items": {"type": "string"}}
        return {"type": "string"}

    if origin in (list, tuple, set):
        item_schema = _python_type_to_json_schema(args[0]) if args else {"type": "string"}
        return {"type": "array", "items": item_schema}

    if origin is dict:
        return {"type": "object"}

    if origin in (Callable,):
        return {"type": "string"}

    if origin in (Union, types.UnionType):
        non_none = [arg for arg in args if arg is not type(None)]
        if len(non_none) == 1:
            return _python_type_to_json_schema(non_none[0])

    return {"type": "string"}


def _callable_to_openai_tool(tool_fn: Callable[..., Any]) -> dict[str, Any]:
    """Convert a typed Python callable into an OpenAI-compatible tool schema."""
    signature = inspect.signature(tool_fn)
    type_hints = get_type_hints(tool_fn)
    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in signature.parameters.items():
        annotation = type_hints.get(param_name, param.annotation)
        properties[param_name] = _python_type_to_json_schema(annotation)
        if param.default is inspect._empty:
            required.append(param_name)

    description = (inspect.getdoc(tool_fn) or "").strip()
    if not description:
        description = f"Call tool {tool_fn.__name__}."

    return {
        "type": "function",
        "function": {
            "name": tool_fn.__name__,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def _normalize_tools(tools: list[Any]) -> list[dict[str, Any]]:
    """Normalize tools to OpenAI-compatible schema dicts."""
    normalized: list[dict[str, Any]] = []
    for tool in tools:
        if isinstance(tool, dict):
            normalized.append(tool)
        elif callable(tool):
            normalized.append(_callable_to_openai_tool(tool))
        else:
            raise TypeError(f"Unsupported tool definition type: {type(tool).__name__}")
    return normalized


def call_llm_with_tools(
    agent_name: str,
    messages: list,
    tools: list,
    tool_executor: Callable[[str, dict | str], str],
    metadata: dict[str, Any] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    max_iterations: int = 5,
    extra_headers: dict[str, str] | None = None,
) -> tuple[str, list]:
    """Call LLM with tools and handle tool calls iteratively using Router.

    The LLM is given the full tool list and drives which tools to call and when.
    Each tool result is fed back into the conversation so the LLM can chain calls
    (e.g. search → select → book) without manual orchestration in the agent.

    Args:
        agent_name: Name of the agent; used for Router model routing.
        messages: Initial list of message dicts (system + user).
        tools: List of tool definitions. Supports either OpenAI-compatible
            tool dicts or typed Python callables.
        tool_executor: Callable ``(function_name, arguments) -> json_str`` that
            dispatches tool calls (local or via MCP server).
        metadata: Additional metadata attributes for observability.
        temperature: Sampling temperature (default 0.7).
        max_tokens: Maximum tokens in response.
        max_iterations: Maximum tool-call iterations before returning.
        extra_headers: Additional headers merged into the default
            ``{"X-AGENT": agent_name}``.

    Returns:
        Tuple of (final_text_content, tool_results) where ``tool_results`` is a
        list of dicts with keys ``tool_call_id``, ``function_name``,
        ``arguments``, and ``result``.
    """
    router = _get_router()
    model_name = agent_name if agent_name else "default"
    tool_results: list[dict[str, Any]] = []
    current_messages = messages.copy()
    final_content = ""
    normalized_tools = _normalize_tools(tools)

    base_metadata = {"agent": agent_name, "model_name": model_name, **(metadata or {})}
    headers = {"X-AGENT": agent_name, **(extra_headers or {})}

    for iteration in range(max_iterations):
        kwargs: dict[str, Any] = {
            "model": model_name,
            "messages": current_messages,
            "tools": normalized_tools,
            "tool_choice": "auto",
            "metadata": {**base_metadata, "iteration": iteration},
            "temperature": temperature or 0.7,
            "extra_headers": headers,
        }
        if max_tokens:
            kwargs["max_tokens"] = max_tokens

        try:
            response = router.completion(**kwargs)
        except litellm.exceptions.NotFoundError:
            print(f"[LLM Warning] Model '{model_name}' not found in config, using 'default'")
            kwargs["model"] = "default"
            response = router.completion(**kwargs)
        except Exception as e:
            print(f"[LLM Error] Agent: {agent_name}, Model: {model_name}")
            print(f"[LLM Error] {e!s}")
            raise

        message = response.choices[0].message
        final_content = message.content or ""

        # No tool calls – LLM is done
        if not message.tool_calls:
            return final_content, tool_results

        # Append the assistant turn so the LLM has context on the next iteration
        current_messages.append(message.model_dump())

        # Execute each tool call requested by the LLM
        for tool_call in message.tool_calls:
            function_name = tool_call.function.name
            arguments = tool_call.function.arguments

            result = tool_executor(function_name, arguments)

            tool_results.append(
                {
                    "tool_call_id": tool_call.id,
                    "function_name": function_name,
                    "arguments": arguments,
                    "result": result,
                }
            )

            current_messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )

    return final_content, tool_results
