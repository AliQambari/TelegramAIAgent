"""OpenAI tool schemas for the executor domain."""

from typing import Any, Dict, List

EXECUTOR_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "resolve_contact_chat",
            "description": (
                "Resolve a contact name or @username to a concrete chat_id. "
                "Use this before cross-chat send/pin actions when identity is ambiguous."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_query": {"type": "string"},
                    "strict": {
                        "type": "boolean",
                        "description": "If true, fails when multiple contacts tie for best match.",
                    },
                },
                "required": ["contact_query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_message_to_contact",
            "description": (
                "Resolve a contact and send a message to the resolved chat in one deterministic step."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_query": {"type": "string"},
                    "message": {"type": "string"},
                    "strict": {"type": "boolean"},
                },
                "required": ["contact_query", "message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_and_pin_to_contact",
            "description": (
                "Resolve a contact, send a message, and pin that exact new message "
                "in the target chat."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "contact_query": {"type": "string"},
                    "message": {"type": "string"},
                    "strict": {"type": "boolean"},
                },
                "required": ["contact_query", "message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_chat_sequence",
            "description": (
                "General deterministic multi-step executor for cross-chat/bot interaction. "
                "Supports action steps like resolve, send, wait_reply, capture_latest, "
                "press_button, pin_last_sent, and sleep."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "target_query": {
                        "type": "string",
                        "description": "Initial contact name or @username to resolve as active chat.",
                    },
                    "steps": {
                        "type": "array",
                        "description": (
                            "Ordered list of step objects. Each step must include action. "
                            "Example actions: send, wait_reply, press_button, capture_latest."
                        ),
                        "items": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string"},
                                "target_query": {"type": "string"},
                                "query": {"type": "string"},
                                "text": {"type": "string"},
                                "message": {"type": "string"},
                                "timeout_seconds": {"type": "integer"},
                                "after_message_id": {"type": "integer"},
                                "button_text": {"type": "string"},
                                "button_index": {"type": "integer"},
                                "message_id": {"type": "integer"},
                                "message_source": {"type": "string"},
                                "wait_reply": {"type": "boolean"},
                                "seconds": {"type": "integer"},
                                "strict": {"type": "boolean"},
                            },
                            "required": ["action"],
                        },
                    },
                    "default_wait_seconds": {"type": "integer"},
                    "strict": {"type": "boolean"},
                    "stop_on_error": {"type": "boolean"},
                },
                "required": ["target_query", "steps"],
            },
        },
    },
]

__all__ = ["EXECUTOR_TOOL_SCHEMAS"]
