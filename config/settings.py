"""Load Groq settings from the environment, Streamlit secrets or local dotenv."""

import os
import re
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr, ValidationError

from core.exceptions import ConfigurationError

DEFAULT_MODEL = "openai/gpt-oss-120b"
DEFAULT_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseModel):
    api_key: SecretStr = Field(min_length=1, repr=False)
    model: str = DEFAULT_MODEL
    timeout_seconds: float = Field(default=20, gt=0, le=120)
    max_attempts: int = Field(default=3, ge=1, le=5)


def load_settings(
    secrets: Mapping[str, object] | None = None,
    *,
    env_file: Path = DEFAULT_ENV_FILE,
) -> Settings:
    """Resolve configuration with secrets, environment, then dotenv precedence."""
    local = dotenv_values(env_file, interpolate=False, encoding="utf-8-sig")
    secrets = secrets if secrets is not None else {}

    def value(name: str, default: str = "") -> str:
        configured = secrets.get(name, os.environ.get(name, local.get(name, default)))
        return "" if configured is None else str(configured).strip()

    api_key = value("GROQ_API_KEY")
    if not api_key:
        raise ConfigurationError("Set GROQ_API_KEY in your environment or Streamlit secrets.")
    model = value("GROQ_MODEL", DEFAULT_MODEL)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)?", model):
        raise ConfigurationError("Set GROQ_MODEL to a valid Groq model ID.")
    try:
        return Settings(
            api_key=api_key,
            model=model,
            timeout_seconds=value("GROQ_TIMEOUT_SECONDS", "20"),
            max_attempts=value("GROQ_MAX_ATTEMPTS", "3"),
        )
    except ValidationError:
        raise ConfigurationError(
            "Set GROQ_TIMEOUT_SECONDS to a positive number up to 120 and "
            "GROQ_MAX_ATTEMPTS to an integer from 1 to 5."
        ) from None
