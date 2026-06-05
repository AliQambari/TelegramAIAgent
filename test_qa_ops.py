from app.handlers.qa_ops import (
    _answer_system_prompt,
    _build_user_prompt,
    _looks_persian,
    _shorten_for_tts,
    _strip_answer_flags,
)


def test_strip_answer_tts_flags():
    text, speak = _strip_answer_flags("-tts explain this naturally")
    assert text == "explain this naturally"
    assert speak is True


def test_english_prompt_focuses_on_learning():
    prompt = _answer_system_prompt("english")
    assert "English learning" in prompt or "English-learning" in prompt
    assert "native" in prompt


def test_build_user_prompt_includes_source_and_instruction():
    prompt = _build_user_prompt("Can I say this?", "correct it", "english")
    assert "correct it" in prompt
    assert "Can I say this?" in prompt


def test_persian_detection():
    assert _looks_persian("سلام خوبی؟") is True
    assert _looks_persian("hello, how are you?") is False


def test_shorten_for_tts():
    value = _shorten_for_tts("a" * 1300, max_chars=20)
    assert value == "a" * 17 + "..."

