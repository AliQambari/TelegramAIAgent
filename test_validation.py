import asyncio
import os

os.environ["TELEGRAM_API_ID"] = "12345"
os.environ["TELEGRAM_API_HASH"] = "dummy_hash"

from services.telegram.messaging_api import validate_id


@validate_id("user_id", "chat_id", "user_ids")
async def dummy_function(**kwargs):
    return "success", kwargs


def _run_dummy(**kwargs):
    return asyncio.run(dummy_function(**kwargs))


def test_valid_integer_id():
    result, kwargs = _run_dummy(user_id=12345)
    assert result == "success"
    assert kwargs["user_id"] == 12345


def test_valid_negative_integer_id():
    result, kwargs = _run_dummy(chat_id=-100123456)
    assert result == "success"
    assert kwargs["chat_id"] == -100123456


def test_valid_string_integer_id():
    result, kwargs = _run_dummy(user_id="12345")
    assert result == "success"
    assert kwargs["user_id"] == 12345


def test_valid_username():
    result, kwargs = _run_dummy(user_id="@test_user")
    assert result == "success"
    assert kwargs["user_id"] == "@test_user"


def test_valid_username_without_at():
    result, kwargs = _run_dummy(user_id="test_user_long_enough")
    assert result == "success"
    assert kwargs["user_id"] == "test_user_long_enough"


def test_valid_list_of_ids():
    result, kwargs = _run_dummy(user_ids=[123, "456", "@test_user"])
    assert result == "success"
    assert kwargs["user_ids"] == [123, 456, "@test_user"]


def test_invalid_float_id():
    result = _run_dummy(user_id=123.45)
    assert "Invalid user_id" in result
    assert "Type must be an integer or a string" in result


def test_invalid_string_id():
    result = _run_dummy(user_id="inv")
    assert "Invalid user_id" in result
    assert "Must be a valid integer ID, or a username string" in result


def test_integer_out_of_range():
    result = _run_dummy(user_id=2**64)
    assert "Invalid user_id" in result
    assert "out of the valid integer range" in result


def test_invalid_item_in_list():
    result = _run_dummy(user_ids=[123, "456", 123.45])
    assert "Invalid user_ids" in result
    assert "Type must be an integer or a string" in result


def test_no_id_provided():
    result, kwargs = _run_dummy()
    assert result == "success"
    assert kwargs == {}


def test_none_id_provided():
    result, kwargs = _run_dummy(user_id=None)
    assert result == "success"
    assert kwargs["user_id"] is None

