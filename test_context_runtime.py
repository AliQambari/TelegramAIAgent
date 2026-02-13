from infrastructure.context.runtime import (
    clear_pending_clarification,
    clear_context,
    get_context_summary,
    get_pending_clarification,
    inspect_context,
    set_pending_clarification,
    update_from_event,
    update_from_tool_call,
    update_from_turn,
)


def test_context_lifecycle():
    chat_id = 987654321
    clear_context(chat_id)

    assert inspect_context(chat_id) is None
    assert get_context_summary(chat_id) == ""

    update_from_tool_call(
        chat_id,
        "send_message",
        {"chat_id": 12345, "message_id": 77, "message": "hello"},
        "ok",
    )
    update_from_turn(chat_id, "send hello", "done")

    payload = inspect_context(chat_id)
    assert payload is not None
    assert payload["last_target_chat_id"] == 12345
    assert payload["last_message_id"] == 77
    assert "send hello" in payload["last_user_command"]

    summary = get_context_summary(chat_id)
    assert "Working context" in summary
    assert "send_message" in summary

    assert clear_context(chat_id) is True
    assert inspect_context(chat_id) is None


def test_update_from_event_sets_ids_from_reply():
    chat_id = 123456
    clear_context(chat_id)

    update_from_event(chat_id, command_message_id=400, replied_message_id=321)
    payload = inspect_context(chat_id)

    assert payload is not None
    assert payload["last_target_chat_id"] == chat_id
    assert payload["last_command_message_id"] == 400
    assert payload["last_message_id"] == 321


def test_update_from_tool_call_extracts_ids_from_result_text():
    chat_id = 333
    clear_context(chat_id)

    update_from_tool_call(
        chat_id,
        "send_message",
        {},
        "Message sent successfully. Chat ID: 55555, Message ID: 42",
    )
    payload = inspect_context(chat_id)
    assert payload is not None
    assert payload["last_target_chat_id"] == 55555
    assert payload["last_message_id"] == 42

    # Ensure later tool calls can overwrite with newer IDs.
    update_from_tool_call(
        chat_id,
        "pin_message",
        {},
        "Message 99 pinned in chat 77777.",
    )
    payload = inspect_context(chat_id)
    assert payload is not None
    assert payload["last_target_chat_id"] == 77777
    assert payload["last_message_id"] == 99


def test_update_from_tool_call_handles_message_ids_lists():
    chat_id = 444
    clear_context(chat_id)

    update_from_tool_call(
        chat_id,
        "bulk_forward_messages",
        {"to_chat_id": "987654", "message_ids": [3, 7, 12]},
        "ok",
    )
    payload = inspect_context(chat_id)
    assert payload is not None
    assert payload["last_target_chat_id"] == 987654
    assert payload["last_message_id"] == 12


def test_update_from_tool_call_keeps_username_target_refs():
    chat_id = 555
    clear_context(chat_id)

    update_from_tool_call(
        chat_id,
        "send_message",
        {"chat_id": "@cloudadbot", "message": "/start"},
        "Message sent successfully.",
    )
    payload = inspect_context(chat_id)
    assert payload is not None
    assert payload["last_target_chat_id"] == "@cloudadbot"


def test_pending_clarification_lifecycle():
    chat_id = 777123
    clear_context(chat_id)

    assert get_pending_clarification(chat_id) is None
    set_pending_clarification(
        chat_id,
        {
            "kind": "contact_target",
            "query": "ali",
            "choices": [{"chat_id": 1, "name": "Ali Q", "username": "aliq"}],
        },
    )

    pending = get_pending_clarification(chat_id)
    assert pending is not None
    assert pending["kind"] == "contact_target"
    assert pending["query"] == "ali"
    assert pending["choices"][0]["chat_id"] == 1

    summary = get_context_summary(chat_id)
    assert "pending_clarification: yes" in summary

    assert clear_pending_clarification(chat_id) is True
    assert get_pending_clarification(chat_id) is None
