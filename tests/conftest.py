"""Shared synthetic responses and isolated configuration."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.setenv("APP_AUTH_MODE", "guest")
    for name in ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_TIMEOUT_SECONDS", "GROQ_MAX_ATTEMPTS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def question_payload():
    return [
        {"question": f"Question {number}?", "why": "Checks understanding.",
         "ideal_answer": "Explain the tradeoff.", "tip": "Use an example."}
        for number in range(1, 4)
    ]


@pytest.fixture
def feedback_payload():
    return {
        "score": 8, "technical_accuracy": "Correct.", "communication": "Clear.",
        "confidence": "Direct.", "strengths": "Good example.", "weaknesses": "Add context.",
        "improved_answer": "Explain the constraint and the decision.",
    }


def completion(content, finish_reason="stop"):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish_reason)]
    )


@pytest.fixture
def stub_groq(monkeypatch):
    """Replace only the external SDK boundary."""
    factory = Mock()
    monkeypatch.setattr("core.llm_client.Groq", factory)
    return factory, factory.return_value.chat.completions.create


@pytest.fixture
def respond(stub_groq):
    def use(payload):
        stub_groq[1].return_value = completion(json.dumps(payload))
    return use
