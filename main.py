#!/usr/bin/env python3
"""Bot bootstrap and runtime wiring."""

import asyncio
import os
from dataclasses import dataclass
from typing import Optional

import openai
from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.sessions import StringSession

from agents import initialize_agent_clients
from agents.drive.tools import set_drive_client
from agents.schedule.tools import (
    initialize_channel_forwarder,
    set_function_map as set_schedule_function_map,
    sync_all_schedules,
)
from agents.workflow.tools import set_function_map as set_workflow_function_map
from app.handlers import (
    register_model_and_ai_handlers,
    register_ops_handlers,
    register_system_handlers,
)
from app.runtime import AppRuntime
from core.function_registry import (
    FUNCTION_MAP,
    TOOL_GROUPS,
    assert_agent_config,
    assert_core_tools,
    assert_group_alignment,
    assert_tool_schemas,
)
from core.router import AGENTS, CORE_TOOLS
from core.tool_schemas import TOOLS, TOOL_SCHEMA_GROUPS
from infrastructure.scheduling.runtime import scheduler
from services.storage import dropbox_service

@dataclass(frozen=True)
class RuntimeConfig:
    """Validated startup configuration from environment variables."""

    api_id: int
    api_hash: str
    session_string: str
    openrouter_api_key: Optional[str]
    groq_api_key: Optional[str]
    mistral_api_key: Optional[str]


def _get_required_env(name: str) -> str:
    value = (os.getenv(name) or "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def load_runtime_config(*, use_dotenv: bool = True) -> RuntimeConfig:
    """Load and validate runtime config from env."""
    if use_dotenv:
        load_dotenv()

    api_id_raw = _get_required_env("TELEGRAM_API_ID")
    try:
        api_id = int(api_id_raw)
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_API_ID must be an integer") from exc

    api_hash = _get_required_env("TELEGRAM_API_HASH")
    session_string = _get_required_env("TELEGRAM_SESSION_STRING")

    openrouter_api_key = (os.getenv("OPENROUTER_API_KEY") or "").strip() or None
    groq_api_key = (os.getenv("GROQ_API_KEY") or "").strip() or None
    mistral_api_key = (os.getenv("MISTRAL_API_KEY") or "").strip() or None

    if not any([openrouter_api_key, groq_api_key, mistral_api_key]):
        raise RuntimeError(
            "Add at least one provider key: OPENROUTER_API_KEY, GROQ_API_KEY, or MISTRAL_API_KEY"
        )

    return RuntimeConfig(
        api_id=api_id,
        api_hash=api_hash,
        session_string=session_string,
        openrouter_api_key=openrouter_api_key,
        groq_api_key=groq_api_key,
        mistral_api_key=mistral_api_key,
    )


def build_runtime(config: RuntimeConfig) -> AppRuntime:
    """Create app runtime from validated config."""
    client = TelegramClient(StringSession(config.session_string), config.api_id, config.api_hash)

    openrouter_client = None
    if config.openrouter_api_key:
        openrouter_client = openai.OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=config.openrouter_api_key,
        )

    groq_client = None
    if config.groq_api_key:
        groq_client = openai.OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=config.groq_api_key,
        )

    mistral_client = None
    if config.mistral_api_key:
        mistral_client = openai.OpenAI(
            base_url="https://api.mistral.ai/v1",
            api_key=config.mistral_api_key,
        )

    if openrouter_client:
        active_openai_client = openrouter_client
        active_provider = "openrouter"
    elif groq_client:
        active_openai_client = groq_client
        active_provider = "groq"
    else:
        active_openai_client = mistral_client
        active_provider = "mistral"

    runtime = AppRuntime(
        client=client,
        openai_client=active_openai_client,
        openrouter_client=openrouter_client,
        groq_client=groq_client,
        mistral_client=mistral_client,
        current_model=None,
        current_provider=active_provider,
        groq_api_key=config.groq_api_key,
        mistral_api_key=config.mistral_api_key,
        tools=TOOLS,
        function_map=FUNCTION_MAP,
    )

    # Function registry / validation
    set_schedule_function_map(FUNCTION_MAP)
    set_workflow_function_map(FUNCTION_MAP)
    assert_tool_schemas(TOOLS, FUNCTION_MAP)
    assert_group_alignment(TOOL_SCHEMA_GROUPS, TOOL_GROUPS)
    assert_agent_config(AGENTS, FUNCTION_MAP)
    assert_core_tools(CORE_TOOLS, FUNCTION_MAP)

    # Handler registration
    register_model_and_ai_handlers(runtime)
    register_ops_handlers(runtime)
    register_system_handlers(runtime)

    return runtime


async def main_bot(runtime: AppRuntime):
    """Start scheduler, initialize services, and run bot loop."""
    client = runtime.client
    print("Starting bot...")
    scheduler.start()
    await client.start()
    initialize_agent_clients(
        client,
        openai_client=runtime.openai_client,
        current_model_ref=lambda: runtime.current_model,
    )
    initialize_channel_forwarder(client, scheduler)
    set_drive_client(client)
    dropbox_service.client = client
    sync_all_schedules()
    print(f"[ok] Bot running - {len(TOOLS)} tools, {len(FUNCTION_MAP)} functions")
    await client.run_until_disconnected()


def main() -> None:
    """Project entrypoint for console script `telegram-mcp`."""
    try:
        config = load_runtime_config()
        runtime = build_runtime(config)
    except RuntimeError as exc:
        print(f"[error] {exc}")
        raise SystemExit(1) from exc
    asyncio.run(main_bot(runtime))


if __name__ == "__main__":
    main()
