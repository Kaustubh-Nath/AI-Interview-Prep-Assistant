import json
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from core.exceptions import ResponseError
from core.text import redact_contacts
from models.intelligence import JobContext
from services.job_analyzer import analyze_job


def claim(label, quote=None, provenance="documented", **extra):
    return {"label": label, "quote": quote or label, "provenance": provenance, **extra}


def job_payload(**fields):
    data = {key: None if key in ("company", "title", "seniority") else []
            for key in JobContext.model_fields}
    return data | fields


def fake_client(response):
    client = Mock()
    client.complete.return_value = json.dumps(response)
    return client


def test_job_preserves_required_preferred_and_missing_company():
    text = "Required: Python. Preferred: SQL. Minimum 2 years in Python."
    client = fake_client(job_payload(
        required_skills=[claim("Python", "Required: Python.", kind="technical")],
        preferred_skills=[claim("SQL", "Preferred: SQL.", kind="technical")],
        experience=[claim("Python", "Minimum 2 years in Python.", minimum_months=24)],
    ))
    result = analyze_job(client, text)
    assert result.company is None
    assert result.required_skills[0].label == "Python"
    assert result.preferred_skills[0].label == "SQL"
    assert result.experience[0].minimum_months == 24


@pytest.mark.parametrize(("quote", "minimum"), [
    ("Python: 2 years preferred.", 24),
    ("Minimum 2–5 years in Python.", 60),
    ("Minimum 2 years in Python.", 48),
    ("Python experience ideally three years.", 36),
])
def test_nonminimum_or_unverified_duration_is_unknown(quote, minimum):
    client = fake_client(job_payload(experience=[claim("Python", quote, minimum_months=minimum)]))
    assert analyze_job(client, quote).experience[0].minimum_months is None


def test_job_schema_rejects_fabricated_company_and_incorrect_types():
    with pytest.raises(ValidationError):
        JobContext.model_validate(job_payload(company=claim("Example", "Generic team", "inferred")))
    with pytest.raises(ValidationError):
        JobContext.model_validate(job_payload(required_skills="Python"))


def test_redacts_common_contact_data_and_normalizes_text():
    raw = (
        "Name: Synthetic Contact\r\nEmail: candidate@example.test\r\n"
        "Call +91 98765 43210 at 24 Example Road\n"
        "https://example.test/candidate\nUsed Ｐｙｔｈｏｎ    for analysis."
    )
    safe = redact_contacts(raw)
    for private in ("Synthetic Contact", "example.test", "98765", "Example Road"):
        assert private not in safe
    assert "Used Python for analysis." in safe


def test_optional_evidence_cannot_create_a_required_skill():
    text = "Python preferred. SQL required."
    client = fake_client(job_payload(
        required_skills=[claim("Python", "Python preferred.", kind="technical")],
        preferred_skills=[claim("SQL", "SQL required.", kind="technical")],
    ))
    result = analyze_job(client, text)
    assert result.required_skills[0].provenance == "inferred"
    assert result.preferred_skills[0].provenance == "inferred"


def test_redaction_preserves_standalone_skills_and_role_headers():
    assert redact_contacts("Python SQL") == "Python SQL"
    assert redact_contacts("Python Developer\nBuilt dashboards").startswith("Python Developer")

def test_job_rejects_fabricated_source_quotes():
    client = fake_client(job_payload(required_skills=[claim("Python", "Python required.", kind="technical")]))
    with pytest.raises(ResponseError, match="verifiable source quote"):
        analyze_job(client, "Preferred: SQL.")
