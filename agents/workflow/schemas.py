"""OpenAI tool schemas for the workflow domain."""

from typing import Any, Dict, List

WORKFLOW_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "preview_workflow_steps",
            "description": (
                "Validate a proposed multi-step workflow without executing it. "
                "Use before run_workflow_steps for safety checks."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "steps": {
                        "type": "array",
                        "description": "List of steps with tool/function and args/kwargs.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tool": {"type": "string"},
                                "function": {"type": "string"},
                                "name": {"type": "string"},
                                "args": {"type": "object"},
                                "kwargs": {"type": "object"},
                            },
                        },
                    }
                },
                "required": ["steps"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_workflow_steps",
            "description": (
                "Execute a deterministic sequence of tool calls. "
                "Use for explicit step-by-step task execution."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "steps": {
                        "type": "array",
                        "description": "List of steps with tool/function and args/kwargs.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tool": {"type": "string"},
                                "function": {"type": "string"},
                                "name": {"type": "string"},
                                "args": {"type": "object"},
                                "kwargs": {"type": "object"},
                            },
                        },
                    },
                    "stop_on_error": {
                        "type": "boolean",
                        "description": "Stop immediately after a failed step (default true).",
                    },
                },
                "required": ["steps"],
            },
        },
    },
]

__all__ = ["WORKFLOW_TOOL_SCHEMAS"]

