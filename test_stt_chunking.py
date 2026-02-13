from services.telegram.assistant_api import (
    _looks_like_provider_size_error,
    _stt_chunk_seconds,
    _stt_chunk_threshold_bytes,
)


def test_provider_size_error_detection_by_status_code():
    assert _looks_like_provider_size_error(413, "")


def test_provider_size_error_detection_by_message_content():
    assert _looks_like_provider_size_error(400, "File too large for this endpoint")
    assert _looks_like_provider_size_error(400, "payload exceeds max file size")
    assert not _looks_like_provider_size_error(400, "invalid api key")


def test_stt_chunk_threshold_env_clamping(monkeypatch):
    monkeypatch.setenv("STT_PROVIDER_MAX_MB", "1")
    assert _stt_chunk_threshold_bytes() == 4 * 1024 * 1024

    monkeypatch.setenv("STT_PROVIDER_MAX_MB", "500")
    assert _stt_chunk_threshold_bytes() == 200 * 1024 * 1024


def test_stt_chunk_seconds_env_clamping(monkeypatch):
    monkeypatch.setenv("STT_CHUNK_SECONDS", "10")
    assert _stt_chunk_seconds() == 30

    monkeypatch.setenv("STT_CHUNK_SECONDS", "5000")
    assert _stt_chunk_seconds() == 1800
