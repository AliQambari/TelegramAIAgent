"""OpenAI tool schemas for the observability domain."""

from typing import Any, Dict, List

OBSERVABILITY_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "run_architecture_checks",
            "description": (
                "Run architecture validation checks for registry, schemas, and router ownership."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tool_inventory",
            "description": "List all registered tools grouped by agent/domain.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_context_snapshot",
            "description": "Inspect short-lived working context for a chat.",
            "parameters": {
                "type": "object",
                "properties": {"chat_id": {"type": "integer"}},
                "required": ["chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_runtime_health_report",
            "description": "Get runtime health diagnostics for scheduler, services, DB files, and LLM wiring.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

__all__ = ["OBSERVABILITY_TOOL_SCHEMAS"]

