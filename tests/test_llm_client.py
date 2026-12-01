import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import httpx
import pytest
from groq import APIConnectionError, APIStatusError, APITimeoutError, Groq

from config.settings import load_settings
from core.exceptions import ProviderError, ResponseError
from core.llm_client import GroqClient
from conftest import completion

REQUEST = httpx.Request("POST", "https://api.groq.invalid/completions")


def status_error(status, code=None, retry_after=None):
    headers = {} if retry_after is None else {"retry-after": retry_after}
    response = httpx.Response(status, headers=headers, request=REQUEST)
    return APIStatusError("private provider detail", response=response, body={"code": code})


@pytest.fixture
def client(stub_groq, tmp_path, monkeypatch):
    sleep = Mock()
    monkeypatch.setattr("core.llm_client.time.sleep", sleep)
    settings = load_settings(
        {"GROQ_API_KEY": "unit-test-key", "GROQ_MODEL": "example/model",
         "GROQ_TIMEOUT_SECONDS": 4}, env_file=tmp_path / ".env",
    )
    with GroqClient(settings) as client:
        yield client, sleep


def test_success_and_sdk_configuration(client, stub_groq):
    factory, create = stub_groq
    create.return_value = completion("[]")
    assert client[0].complete("sample") == "[]"
    factory.assert_called_once_with(api_key="unit-test-key", timeout=4.0, max_retries=0)
    assert create.call_args.kwargs["model"] == "example/model"
    assert create.call_args.kwargs["messages"][1]["content"] == "sample"


def test_closes_sdk(stub_groq, tmp_path):
    factory, _ = stub_groq
    settings = load_settings({"GROQ_API_KEY": "sample"}, env_file=tmp_path / ".env")
    with GroqClient(settings):
        pass
    factory.return_value.close.assert_called_once_with()


@pytest.mark.parametrize(("status", "code", "message"), [
    (401, None, "API key"), (403, None, "permissions"), (404, None, "GROQ_MODEL"),
    (400, "model_decommissioned", "GROQ_MODEL"), (400, None, "HTTP 400"),
])
def test_permanent_errors_do_not_retry(client, stub_groq, caplog, status, code, message):
    _, create = stub_groq
    create.side_effect = status_error(status, code)
    with pytest.raises(ProviderError, match=message):
        client[0].complete("private candidate input")
    assert create.call_count == 1
    client[1].assert_not_called()
    for sensitive in ("private provider detail", "private candidate input", "unit-test-key"):
        assert sensitive not in caplog.text


@pytest.mark.parametrize(("error", "message"), [
    (status_error(429), "usage limit"), (status_error(503), "temporarily unavailable"),
    (status_error(408), "timed out"), (APITimeoutError(request=REQUEST), "timed out"),
    (APIConnectionError(request=REQUEST), "connect"),
])
def test_transient_failures_are_bounded(client, stub_groq, error, message):
    _, create = stub_groq
    create.side_effect = error
    with pytest.raises(ProviderError, match=message):
        client[0].complete("test")
    assert create.call_count == 3
    assert client[1].call_args_list == [call(0.5), call(1.0)]


def test_retry_after_then_success(client, stub_groq):
    _, create = stub_groq
    create.side_effect = [status_error(429, retry_after="2"), completion("[]")]
    assert client[0].complete("test") == "[]"
    client[1].assert_called_once_with(2.0)


def test_long_retry_after_avoids_early_retry(client, stub_groq):
    _, create = stub_groq
    create.side_effect = status_error(429, retry_after="30")
    with pytest.raises(ProviderError, match="usage limit"):
        client[0].complete("test")
    assert create.call_count == 1
    client[1].assert_not_called()


@pytest.mark.parametrize(("result", "message"), [
    (SimpleNamespace(choices=[]), "empty"), ("malformed envelope", "invalid response"), (completion(None), "empty"),
    (completion("  "), "empty"), (completion("partial", "length"), "cut off"),
])
def test_unusable_responses_are_controlled(client, stub_groq, result, message):
    _, create = stub_groq
    create.return_value = result
    with pytest.raises(ResponseError, match=message):
        client[0].complete("test")
    create.assert_called_once()


def test_sdk_parses_a_mock_http_completion(monkeypatch, tmp_path):
    def respond(request):
        body = json.loads(request.content)
        assert request.method == "POST"
        assert body["messages"][1]["content"] == "Synthetic interview prompt"
        return httpx.Response(200, json={
            "id": "mock-id", "model": body["model"], "object": "chat.completion",
            "created": 1, "choices": [{
                "index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": "[]"},
            }],
        })

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        "core.llm_client.Groq",
        lambda **options: Groq(http_client=httpx.Client(transport=transport), **options),
    )
    settings = load_settings({"GROQ_API_KEY": "mock-key"}, env_file=tmp_path / ".env")
    with GroqClient(settings) as client:
        assert client.complete("Synthetic interview prompt") == "[]"
