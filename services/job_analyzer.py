"""Extract requirements and verify evidence against a redacted job description."""

from decimal import Decimal
import re

from core.llm_client import GroqClient
from core.validators import validate_response, verify_source_quotes
from models.intelligence import JobContext
from prompts import job_analysis_prompt

_DURATION = re.compile(r"\b(\d+(?:\.\d+)?)\s*\+?\s*[- ]?\s*(years?|yrs?|months?|mos?)\b", re.I)
_PREFERRED = re.compile(r"\b(?:preferred|desirable|nice to have|optional|a plus)\b", re.I)
_REQUIRED = re.compile(r"\b(?:required|mandatory|must have|essential|minimum)\b", re.I)
_ALTERNATIVE = re.compile(r"\b(?:or equivalent|either|one of|or similar)\b", re.I)
_AMBIGUOUS_DURATION = re.compile(r"\b(?:up to|at most|maximum|less than|under|preferred|desirable)\b", re.I)


def analyze_job(client: GroqClient, redacted_text: str) -> JobContext:
    result = validate_response(client.complete(job_analysis_prompt(redacted_text)), JobContext)
    verify_source_quotes(result, redacted_text)
    for item in result.required_skills:
        if _PREFERRED.search(item.quote) or _ALTERNATIVE.search(item.quote):
            item.provenance = "inferred"
    for item in result.preferred_skills:
        if _REQUIRED.search(item.quote) or _ALTERNATIVE.search(item.quote):
            item.provenance = "inferred"
    for item in [*result.education, *result.project_expectations]:
        if _PREFERRED.search(item.quote) or _ALTERNATIVE.search(item.quote):
            item.provenance = "inferred"
    for item in result.experience:
        # Only compare straightforward numeric minimums. Complex cases remain visible.
        matches = _DURATION.findall(item.quote)
        if len(matches) == 1:
            quantity, unit = matches[0]
            # The quantity must express a minimum or occur in an explicit requirement.
            minimum = bool(re.search(
                r"\b(?:minimum|required|at least|must have|requires?)\b|\d\s*\+",
                item.quote, re.I,
            ))
            months = Decimal(quantity) * (12 if unit.lower().startswith("y") else 1)
            if (minimum and not _AMBIGUOUS_DURATION.search(item.quote)
                    and not re.search(r"\d\s*(?:[-–—]|to)\s*\d", item.quote, re.I)
                    and item.provenance == "documented" and item.minimum_months == months):
                continue
        item.minimum_months = None
    return result
