from app.handlers.media_ops import (
    STT_INLINE_MAX_CHARS,
    _extract_stt_transcript_text,
    _is_stt_error_result,
    _should_send_stt_as_file,
)


def test_extract_stt_transcript_from_code_fence():
    raw = "STT Groq Whisper:\n\n```\nhello world\n```"
    assert _extract_stt_transcript_text(raw) == "hello world"


def test_extract_stt_transcript_fallback_plain_text():
    raw = "plain transcript text"
    assert _extract_stt_transcript_text(raw) == "plain transcript text"


def test_is_stt_error_result_detects_common_error_prefixes():
    assert _is_stt_error_result("[error] something failed")
    assert _is_stt_error_result("[error] Mistral API error")
    assert _is_stt_error_result("Error: network timeout")
    assert not _is_stt_error_result("STT Groq Whisper:\n\n```\nhello\n```")


def test_should_send_stt_as_file_forced_or_long():
    short_ok = "ok" * 10
    long_ok = "x" * (STT_INLINE_MAX_CHARS + 1)

    assert _should_send_stt_as_file(short_ok, force_txt=True)
    assert _should_send_stt_as_file(long_ok, force_txt=False)
    assert not _should_send_stt_as_file(short_ok, force_txt=False)


def test_should_not_send_file_for_error_unless_forced():
    err = "[error] provider timeout"
    assert not _should_send_stt_as_file(err, force_txt=False)
    assert _should_send_stt_as_file(err, force_txt=True)
