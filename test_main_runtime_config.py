import pytest

from main import load_runtime_config


def _clear_runtime_env(monkeypatch):
    for name in (
        "TELEGRAM_API_ID",
        "TELEGRAM_API_HASH",
        "TELEGRAM_SESSION_STRING",
        "OPENROUTER_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_load_runtime_config_requires_telegram_api_id(monkeypatch):
    _clear_runtime_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash")
    monkeypatch.setenv("TELEGRAM_SESSION_STRING", "session")
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")

    with pytest.raises(RuntimeError, match="TELEGRAM_API_ID"):
        load_runtime_config(use_dotenv=False)


def test_load_runtime_config_validates_api_id_integer(monkeypatch):
    _clear_runtime_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "not-an-int")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash")
    monkeypatch.setenv("TELEGRAM_SESSION_STRING", "session")
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")

    with pytest.raises(RuntimeError, match="must be an integer"):
        load_runtime_config(use_dotenv=False)


def test_load_runtime_config_requires_provider_key(monkeypatch):
    _clear_runtime_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "12345")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash")
    monkeypatch.setenv("TELEGRAM_SESSION_STRING", "session")

    with pytest.raises(RuntimeError, match="provider key"):
        load_runtime_config(use_dotenv=False)


def test_load_runtime_config_parses_valid_values(monkeypatch):
    _clear_runtime_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_API_ID", "12345")
    monkeypatch.setenv("TELEGRAM_API_HASH", "hash")
    monkeypatch.setenv("TELEGRAM_SESSION_STRING", "session")
    monkeypatch.setenv("MISTRAL_API_KEY", "mistral-key")

    config = load_runtime_config(use_dotenv=False)

    assert config.api_id == 12345
    assert config.api_hash == "hash"
    assert config.session_string == "session"
    assert config.mistral_api_key == "mistral-key"
    assert config.openrouter_api_key is None
    assert config.groq_api_key is None
