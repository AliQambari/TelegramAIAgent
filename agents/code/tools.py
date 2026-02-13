"""Code-execution tools."""

from services.telegram.assistant_api import run_code

TOOL_FUNCTIONS = {
    "run_code": run_code,
}

__all__ = [
    "run_code",
    "TOOL_FUNCTIONS",
]

