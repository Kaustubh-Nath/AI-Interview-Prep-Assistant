"""Text normalization and best-effort removal of contact identifiers."""

import re
import unicodedata

_CONTACT_LINE = re.compile(
    r"^\s*(?:name|full name|address|location|date of birth|dob|phone|mobile|e-?mail|"
    r"linkedin|github|contact|website|nationality|gender)\s*[:：]", re.I
)
_ADDRESS = re.compile(
    r"\b\d{1,6}\s+[\w .'-]{2,50}\b(?:street|st\.|avenue|ave\.|road|rd\.|lane|ln\.|drive|dr\.)\b",
    re.I,
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_URL = re.compile(r"(?:https?://|www\.|(?:linkedin|github)\.com/)\S+", re.I)
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d(). \t-]{7,}\d)(?!\w)")


def normalize_text(text: str) -> str:
    """Normalize Unicode and horizontal whitespace while preserving line breaks."""
    text = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in {"Cc", "Cf", "Cs"})
    return "\n".join(" ".join(line.split()) for line in text.split("\n")).strip()


def redact_contacts(text: str) -> str:
    """Remove common contact patterns from text."""
    lines = normalize_text(text).splitlines()
    cleaned = []
    for line in lines:
        if _CONTACT_LINE.match(line):
            continue
        line = _ADDRESS.sub("[redacted]", _URL.sub("[redacted]", _EMAIL.sub("[redacted]", line)))
        line = _PHONE.sub(
            lambda match: "[redacted]" if sum(c.isdigit() for c in match[0]) >= 9 else match[0],
            line,
        )
        cleaned.append(line)
    return normalize_text("\n".join(cleaned))
