"""OpenAI tool schemas for the meeting domain."""

from typing import Any, Dict, List

MEETING_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "extract_action_items",
            "description": (
                "Extract actionable follow-ups from recent chat messages, including owner and "
                "due time when present."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "limit": {"type": "integer"},
                    "language": {"type": "string"},
                },
                "required": ["chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "build_meeting_brief",
            "description": "Generate a meeting brief with summary and action items.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "limit": {"type": "integer"},
                    "language": {"type": "string"},
                },
                "required": ["chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_action_item",
            "description": (
                "Schedule a reminder for an action item by creating a send_message task "
                "at a specific ISO datetime."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "action_text": {"type": "string"},
                    "run_time_str": {"type": "string"},
                },
                "required": ["chat_id", "action_text", "run_time_str"],
            },
        },
    },
]

__all__ = ["MEETING_TOOL_SCHEMAS"]

