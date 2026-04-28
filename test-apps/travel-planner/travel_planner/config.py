"""
Configuration management for travel planner.
"""
import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMConfig:
    """LLM configuration."""
    config_path: str = "./litellm_config.yaml"
    temperature: float = 0.7
    max_tokens: Optional[int] = None


@dataclass
class ServerConfig:
    """Server configuration."""
    host: str = "0.0.0.0"
    port: int = 8002


@dataclass
class LoggingConfig:
    """Logging configuration."""
    log_file: str = "./logs/travel_planner.json"
    log_level: str = "INFO"


@dataclass
class Config:
    """Main configuration."""
    llm: LLMConfig
    server: ServerConfig
    logging: LoggingConfig


def load_config() -> Config:
    """
    Load configuration from environment variables.
    
    Returns:
        Configuration object
    """
    llm_config = LLMConfig(
        config_path=os.getenv("LITELLM_CONFIG_PATH", "./litellm_config.yaml"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS")) if os.getenv("LLM_MAX_TOKENS") else None
    )
    
    server_config = ServerConfig(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8002"))
    )
    
    logging_config = LoggingConfig(
        log_file=os.getenv("LOG_FILE", "./logs/travel_planner.json"),
        log_level=os.getenv("LOG_LEVEL", "INFO")
    )
    
    return Config(
        llm=llm_config,
        server=server_config,
        logging=logging_config
    )
