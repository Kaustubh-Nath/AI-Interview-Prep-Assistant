"""Sanitized diagnostics for provider and response failures."""

import logging

logger = logging.getLogger("interview_prep")


def log_failure(
    event: str, *, status: int | None = None, attempt: int | None = None,
    token_limit: int | None = None, completion_tokens: int | None = None,
) -> None:
    """Record only caller-defined event names and numeric request metadata."""
    logger.warning(
        "event=%s status=%s attempt=%s token_limit=%s completion_tokens=%s",
        event, status, attempt, token_limit, completion_tokens,
    )


def restrict_provider_logs() -> None:
    """Prevent SDK debug logs from including request options or prompt data."""
    for name in ("groq", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
