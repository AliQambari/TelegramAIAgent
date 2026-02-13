"""Mutable runtime state shared across command handlers."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from telethon import TelegramClient

from infrastructure.text.encoding import normalize_user_text


@dataclass
class AppRuntime:
    """Shared state that handlers mutate at runtime."""

    client: TelegramClient
    openai_client: Any
    openrouter_client: Optional[Any]
    groq_client: Optional[Any]
    mistral_client: Optional[Any]
    current_model: Optional[str]
    current_provider: str
    groq_api_key: Optional[str]
    mistral_api_key: Optional[str]
    tools: list
    function_map: Dict[str, Any]

    def normalize_user_text(self, value: Any) -> str:
        return normalize_user_text(value)

    @staticmethod
    def _format_tool_error(func_name: str, error: Exception) -> str:
        """Return compact user-facing tool error text."""
        message = normalize_user_text(str(error)).replace("\n", " ").strip()
        if len(message) > 220:
            message = message[:217] + "..."
        return f"[error] {func_name} failed: {message}"

    async def call_mcp_function(self, func_name: str, **kwargs):
        """Call registered tool function with stable aliases and normalized output."""
        try:
            kwargs = {k: v for k, v in kwargs.items() if v is not None}
            alias_map = {
                "remove_scheduled_task": "cancel_scheduled_task",
                "cancel_task": "cancel_scheduled_task",
                "remove_task": "cancel_scheduled_task",
                "list_tasks": "list_scheduled_tasks",
            }
            resolved_name = alias_map.get(func_name, func_name)
            func = self.function_map.get(resolved_name)
            if not func:
                return f"Function {func_name} not found"
            result = await func(**kwargs)
            return self.normalize_user_text(result)
        except Exception as e:
            return self._format_tool_error(func_name, e)
