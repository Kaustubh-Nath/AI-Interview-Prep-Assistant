"""Decode and validate assistant responses without exposing raw output."""

import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from core.exceptions import ResponseError
from core.logger import log_failure
from core.text import normalize_text

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)
_JSON_FENCE = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```", re.IGNORECASE | re.DOTALL)


def validate_response(raw: str, schema: type[ResponseModel]) -> ResponseModel:
    """Accept JSON or a single enclosing JSON code fence."""
    text = raw.strip()
    if not text:
        log_failure("empty_response")
        raise ResponseError("The AI returned an empty response. Try again.")
    fence = _JSON_FENCE.fullmatch(text)
    if fence:
        text = fence.group(1)
    try:
        return schema.model_validate_json(text, strict=True)
    except ValidationError:
        log_failure("invalid_response")
        raise ResponseError("The AI returned an invalid response. Try again.") from None


def verify_source_quotes(result: BaseModel, source: str) -> None:
    """Reject extracted claims whose quoted evidence cannot be found in the input."""
    normalized = " ".join(normalize_text(source).split())

    def check(value: object) -> bool:
        if isinstance(value, list):
            return all(check(item) for item in value)
        if isinstance(value, dict):
            if "quote" in value:
                quote = " ".join(normalize_text(value["quote"]).split())
                return bool(quote and quote in normalized)
            return all(check(item) for item in value.values())
        return True

    if not check(result.model_dump()):
        log_failure("unsupported_source_quote")
        raise ResponseError("The AI produced a claim without a verifiable source quote. Try again.")
