import pytest

from config.settings import DEFAULT_MODEL, load_settings
from core.exceptions import ConfigurationError


def test_defaults_and_missing_key(tmp_path):
    env_file = tmp_path / ".env"
    with pytest.raises(ConfigurationError, match="GROQ_API_KEY"):
        load_settings(env_file=env_file)
    settings = load_settings({"GROQ_API_KEY": "secret-test-value"}, env_file=env_file)
    assert settings.model == DEFAULT_MODEL
    assert settings.timeout_seconds == 20
    assert settings.max_attempts == 3
    assert "secret-test-value" not in repr(settings)


def test_source_precedence(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("GROQ_API_KEY=dotenv-key\nGROQ_MODEL=dotenv-model\n", encoding="utf-8")
    secrets = {"GROQ_API_KEY": "streamlit-key", "GROQ_MODEL": "vendor/streamlit-model",
               "GROQ_TIMEOUT_SECONDS": 2.5}
    assert load_settings(env_file=env_file).api_key.get_secret_value() == "dotenv-key"
    assert load_settings(secrets, env_file=env_file).api_key.get_secret_value() == "streamlit-key"
    monkeypatch.setenv("GROQ_MODEL", "environment-model")
    assert load_settings(env_file=env_file).model == "environment-model"
    settings = load_settings(secrets, env_file=env_file)
    assert settings.model == "vendor/streamlit-model"
    assert settings.timeout_seconds == 2.5


@pytest.mark.parametrize(("name", "value"), [
    ("GROQ_MODEL", ""), ("GROQ_MODEL", "bad model"), ("GROQ_MODEL", "a/b/c"),
    ("GROQ_TIMEOUT_SECONDS", "NaN"), ("GROQ_TIMEOUT_SECONDS", "0"),
    ("GROQ_MAX_ATTEMPTS", "0"), ("GROQ_MAX_ATTEMPTS", "6"), ("GROQ_MAX_ATTEMPTS", "2.5"),
])
def test_invalid_configuration_is_sanitized(name, value, tmp_path):
    with pytest.raises(ConfigurationError) as exc:
        load_settings({"GROQ_API_KEY": "private-key", name: value}, env_file=tmp_path / ".env")
    assert name in str(exc.value)
    assert "private-key" not in str(exc.value)
