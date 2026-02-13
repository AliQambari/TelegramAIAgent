"""Handler registration entrypoints."""

from .ai import register_model_and_ai_handlers
from .ops import register_ops_handlers
from .system import register_system_handlers

__all__ = [
    "register_model_and_ai_handlers",
    "register_ops_handlers",
    "register_system_handlers",
]
