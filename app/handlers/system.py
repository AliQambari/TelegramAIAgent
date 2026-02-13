"""System and diagnostics handlers (/health, /ctx, /clearctx, /cheatsheet, /help)."""

import os

from telethon import events

from app.cheatsheet import build_cheatsheet_text, build_help_text
from app.runtime import AppRuntime
from core.validate_architecture import run_all_validations
from infrastructure.context.runtime import clear_context, inspect_context
from infrastructure.scheduling.runtime import scheduler


def register_system_handlers(runtime: AppRuntime) -> None:
    """Register system/diagnostic commands."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"/health", outgoing=True))
    async def health_command(event):
        checks = []

        try:
            run_all_validations()
            checks.append(("architecture", True, "registry/schema/router validation passed"))
        except Exception as e:
            checks.append(("architecture", False, str(e)))

        try:
            scheduler_running = bool(getattr(scheduler, "running", False))
            scheduled_jobs = len(scheduler.get_jobs())
            checks.append(
                (
                    "scheduler",
                    scheduler_running,
                    f"running={scheduler_running}, jobs={scheduled_jobs}",
                )
            )
        except Exception as e:
            checks.append(("scheduler", False, str(e)))

        provider_details = []
        provider_details.append(f"active_provider={runtime.current_provider}")
        provider_details.append(f"active_model={runtime.current_model or 'unset'}")
        provider_details.append(f"openrouter={'ok' if runtime.openrouter_client else 'missing'}")
        provider_details.append(f"groq={'ok' if runtime.groq_client else 'disabled'}")
        provider_details.append(f"mistral={'ok' if runtime.mistral_client else 'disabled'}")
        checks.append(("providers", True, ", ".join(provider_details)))

        try:
            from services.channel_forwarding import forwarder_service
            from services.drive import google_drive_service
            from services.telegram import assistant_api, messaging_api

            bound = (
                messaging_api.client is runtime.client
                and assistant_api.client is runtime.client
                and google_drive_service.client is runtime.client
                and forwarder_service.client is runtime.client
            )
            checks.append(("service_bindings", bound, f"bound={bound}"))
        except Exception as e:
            checks.append(("service_bindings", False, str(e)))

        db_files = ["bot_memory.db", "channel_schedules.db", "scheduled_tasks.db"]
        missing = [name for name in db_files if not os.path.exists(name)]
        if missing:
            existing = [name for name in db_files if os.path.exists(name)]
            if existing:
                checks.append(("db_files", False, f"missing: {', '.join(missing)}"))
            else:
                checks.append(("db_files", True, "not initialized yet (created on first use)"))
        else:
            checks.append(("db_files", True, "all required db files exist"))

        all_ok = all(status for _, status, _ in checks)
        lines = [f"Health: {'OK' if all_ok else 'DEGRADED'}", ""]
        for name, status, detail in checks:
            state = "OK" if status else "FAIL"
            lines.append(f"- {name}: {state} ({detail})")

        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"/ctx", outgoing=True))
    async def ctx_command(event):
        payload = inspect_context(event.chat_id)
        if not payload:
            await event.reply("Context: empty (no recent working context for this chat).")
            return

        lines = [
            "Context Snapshot",
            f"current_chat_id: {event.chat_id}",
            f"current_command_message_id: {event.message.id}",
            f"updated_at: {payload['updated_at']}",
            f"last_target_chat_id: {payload['last_target_chat_id']}",
            f"last_message_id: {payload['last_message_id']}",
            f"last_command_message_id: {payload.get('last_command_message_id')}",
            f"last_user_command: {payload['last_user_command']}",
            f"last_response: {payload['last_response']}",
            f"pending_clarification: {'yes' if payload.get('pending_clarification') else 'no'}",
            "recent_tools:",
        ]
        recent_tools = payload.get("recent_tools", [])
        if not recent_tools:
            lines.append("- none")
        else:
            for item in recent_tools[-5:]:
                lines.append(f"- {item['tool']} | args={item['args']} | result={item['result']}")
        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"/clearctx", outgoing=True))
    async def clearctx_command(event):
        removed = clear_context(event.chat_id)
        await event.reply("[ok] Context cleared." if removed else "Context was already empty.")

    @client.on(events.NewMessage(pattern=r"^/cheatsheet(?:\s+(.+))?$", outgoing=True))
    async def cheatsheet_command(event):
        topic = event.pattern_match.group(1) or ""
        text = build_cheatsheet_text(topic)
        if len(text) > 4000:
            for i in range(0, len(text), 4000):
                await event.reply(text[i : i + 4000])
            return
        await event.reply(text)

    @client.on(events.NewMessage(pattern=r"/help", outgoing=True))
    async def help_command(event):
        await event.reply(build_help_text())
