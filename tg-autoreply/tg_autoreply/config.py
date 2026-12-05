"""Configuration management for tg-autoreply."""

import os
from pathlib import Path
from typing import Any
import yaml
from pydantic import BaseModel, Field
from dotenv import load_dotenv


class ModelsConfig(BaseModel):
    """Model configuration."""
    models: list[str] = Field(default_factory=list)
    model_timeout_seconds: int = 45


class Config(BaseModel):
    """Main configuration."""
    timezone: str = "Europe/Vilnius"
    quiet_hours: list[str] = Field(default_factory=lambda: ["00:00", "08:00"])
    reply_delay_seconds: list[int] = Field(default_factory=lambda: [60, 360])
    typing_speed_cps: int = 6
    max_bot_replies_in_a_row: int = 4
    review_timeout_minutes: int = 30
    history_messages: int = 15
    history_retention_days: int = 30
    models: ModelsConfig = Field(default_factory=ModelsConfig)
    max_reply_chars: int = 400
    persona: str | None = None
    use_style_examples: bool = True


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent.parent / "config.yaml"

    if not config_path.exists():
        return Config()

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    # Handle models config - support both formats:
    # 1. models: {models: [...], model_timeout_seconds: 45}
    # 2. models: [...], model_timeout_seconds: 45 (flat)
    if "models" in data:
        if isinstance(data["models"], list):
            # Flat format: models: [...], model_timeout_seconds: 45
            model_timeout = data.pop("model_timeout_seconds", 45)
            data["models"] = ModelsConfig(models=data["models"], model_timeout_seconds=model_timeout)
        elif isinstance(data["models"], dict):
            # Nested format: models: {models: [...], model_timeout_seconds: 45}
            data["models"] = ModelsConfig(**data["models"])
        else:
            data["models"] = ModelsConfig()
    elif "models" not in data:
        data["models"] = ModelsConfig()

    return Config(**data)


def _parse_env_file(env_path: Path) -> dict[str, str]:
    """Parse .env file manually to handle BOM, CRLF, quotes, and spaces around '='."""
    content = env_path.read_text(encoding="utf-8-sig")  # handles UTF-8 BOM
    # Normalize line endings
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    env_vars = {}
    for line in content.split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Split on first '=' only
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        # Remove surrounding quotes if present
        if (value.startswith('"') and value.endswith('"')) or            (value.startswith("'") and value.endswith("'")):
            value = value[1:-1]
        env_vars[key] = value
    return env_vars


def load_env(env_path: Path | None = None) -> dict[str, str]:
    """Load environment variables from .env file with robust parsing."""
    if env_path is None:
        env_path = Path(__file__).resolve().parent.parent / ".env"

    # First try python-dotenv as fallback
    load_dotenv(env_path, override=True)

    # Then parse manually to handle edge cases and get actual loaded values
    manual_vars = _parse_env_file(env_path) if env_path.exists() else {}

    required = ["BOT_TOKEN", "OPENROUTER_API_KEY", "OWNER_ID"]
    env_vars = {}
    missing = []
    for key in required:
        # Priority: manual parse > os.environ (dotenv) > empty
        value = manual_vars.get(key) or os.getenv(key)
        if not value:
            missing.append(key)
        else:
            env_vars[key] = value

    if missing:
        checked_path = str(env_path.resolve())
        found_vars = {k: v for k, v in manual_vars.items() if k in required}
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}. "
            f"Checked path: {checked_path}. "
            f"Found variable names (values masked): {list(found_vars.keys()) if found_vars else 'none'}"
        )

    return env_vars


# Global config instance
_config: Config | None = None
_env_vars: dict[str, str] | None = None


def get_config() -> Config:
    """Get global config instance."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def get_env() -> dict[str, str]:
    """Get global env vars instance."""
    global _env_vars
    if _env_vars is None:
        _env_vars = load_env()
    return _env_vars


def reload_config() -> Config:
    """Reload configuration from disk."""
    global _config, _env_vars
    _config = load_config()
    _env_vars = load_env()
    return _config
