"""Agent runtime wiring helpers."""

from typing import Callable, Optional


def initialize_agent_clients(
    telegram_client,
    openai_client=None,
    current_model_ref: Optional[Callable[[], str]] = None,
) -> None:
    """Wire shared runtime clients into backend adapters."""
    from services.telegram import messaging_api, assistant_api

    messaging_api.client = telegram_client
    assistant_api.client = telegram_client

    if openai_client is not None:
        assistant_api.openai_client = openai_client

    if current_model_ref is not None:
        assistant_api.current_model_ref = current_model_ref


def set_agent_openai_client(openai_client) -> None:
    """Update the active LLM client used by utility and internet tools."""
    from services.telegram import assistant_api

    assistant_api.openai_client = openai_client


__all__ = [
    "initialize_agent_clients",
    "set_agent_openai_client",
]
