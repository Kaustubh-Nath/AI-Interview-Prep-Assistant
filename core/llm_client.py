"""Groq chat transport with a single bounded retry policy."""

from json import JSONDecodeError
import math
import time

from groq import APIConnectionError, APIResponseValidationError, APIStatusError, APITimeoutError, Groq

from config.settings import Settings
from core.exceptions import ProviderError, ResponseError
from core.logger import log_failure, restrict_provider_logs
from prompts import SYSTEM_PROMPT

_MAX_BACKOFF_SECONDS = 8.0
_MODEL_ERROR_CODES = {"model_decommissioned", "model_not_found", "model_not_supported"}


def _provider_code(error: APIStatusError) -> str | None:
    body = error.body
    if isinstance(body, dict):
        body = body.get("error", body)
    code = body.get("code") if isinstance(body, dict) else None
    return code if isinstance(code, str) else None


def _status_failure(error: APIStatusError) -> tuple[str, str, bool]:
    status = error.status_code
    code = _provider_code(error)
    if status == 401:
        return "authentication", "Groq rejected the API key. Check GROQ_API_KEY.", False
    if status == 404 or code in _MODEL_ERROR_CODES:
        return "model", "The Groq model is unavailable. Check GROQ_MODEL and project access.", False
    if status == 403:
        return "permission", "Groq denied access. Check your project and model permissions.", False
    if status == 429:
        return "rate_limit", "Groq's usage limit was reached. Try again later.", True
    if status == 408:
        return "timeout", "The Groq request timed out. Try again.", True
    if 500 <= status < 600:
        return "server", "Groq is temporarily unavailable. Try again later.", True
    return "request", f"Groq rejected the request (HTTP {status}). Check the input and model settings.", False


def _retry_delay(attempt: int, retry_after: str | None) -> float | None:
    delay = min(0.5 * 2 ** (attempt - 1), _MAX_BACKOFF_SECONDS)
    if retry_after:
        try:
            seconds = float(retry_after)
        except ValueError:
            return delay
        if math.isfinite(seconds):
            if seconds > _MAX_BACKOFF_SECONDS:
                return None
            return max(delay, seconds)
    return delay


class GroqClient:
    """Send prompts without exposing provider payloads or credentials."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        restrict_provider_logs()
        self.client = Groq(
            api_key=settings.api_key.get_secret_value(),
            timeout=settings.timeout_seconds,
            max_retries=0,
        )

    def __enter__(self) -> "GroqClient":
        return self

    def __exit__(self, *_: object) -> None:
        self.client.close()

    def complete(self, prompt: str) -> str:
        """Return complete assistant text or raise a controlled application error."""
        for attempt in range(1, self.settings.max_attempts + 1):
            status = None
            retry_after = None
            try:
                completion = self.client.chat.completions.create(
                    model=self.settings.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0.3,
                    max_completion_tokens=4096,
                )
            except APITimeoutError:
                event, message, retry = "timeout", "The Groq request timed out. Try again.", True
            except APIConnectionError:
                event, message, retry = "network", "Could not connect to Groq. Try again.", True
            except APIStatusError as error:
                status = error.status_code
                retry_after = error.response.headers.get("retry-after")
                event, message, retry = _status_failure(error)
            except (APIResponseValidationError, JSONDecodeError):
                log_failure("invalid_provider_response")
                raise ResponseError("Groq returned an invalid response. Try again.") from None
            else:
                choices = getattr(completion, "choices", None)
                if not isinstance(choices, list):
                    log_failure("invalid_provider_response")
                    raise ResponseError("Groq returned an invalid response. Try again.")
                choice = choices[0] if choices else None
                finish_reason = getattr(choice, "finish_reason", None)
                if finish_reason == "length":
                    used = getattr(getattr(completion, "usage", None), "completion_tokens", None)
                    log_failure(
                        "truncated_response", token_limit=4096,
                        completion_tokens=used if type(used) is int else None,
                    )
                    raise ResponseError("The AI response was cut off. Try again.")
                content = getattr(getattr(choice, "message", None), "content", None)
                if not isinstance(content, str) or not content.strip():
                    log_failure("empty_response")
                    raise ResponseError("The AI returned an empty response. Try again.")
                return content

            log_failure(event, status=status, attempt=attempt)
            delay = _retry_delay(attempt, retry_after)
            if not retry or attempt == self.settings.max_attempts or delay is None:
                raise ProviderError(message, event)
            time.sleep(delay)

        raise AssertionError("Groq attempt count must be positive")
