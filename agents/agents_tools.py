"""Convenience helpers for collecting agent tool functions."""

from core.function_registry import FUNCTION_MAP, TOOL_GROUPS


def get_all_tool_functions():
    """Return a shallow copy of the registered function map."""
    return dict(FUNCTION_MAP)


__all__ = [
    "TOOL_GROUPS",
    "FUNCTION_MAP",
    "get_all_tool_functions",
]
