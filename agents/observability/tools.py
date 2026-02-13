"""Runtime diagnostics and observability tools."""

import os
from typing import List

from infrastructure.context.runtime import inspect_context
from infrastructure.scheduling.runtime import scheduler
from services.channel_forwarding import forwarder_service
from services.drive import google_drive_service
from services.telegram import assistant_api, messaging_api

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def run_architecture_checks() -> str:
    """Run architecture validations and report result."""
    try:
        from core.validate_architecture import run_all_validations

        run_all_validations()
        return "architecture_validation_ok"
    except Exception as e:
        return f"architecture_validation_failed: {e}"


async def list_tool_inventory() -> str:
    """List registered tools grouped by domain for fast debugging."""
    from core.function_registry import FUNCTION_MAP, TOOL_GROUPS

    lines: List[str] = [f"Tool inventory: {len(FUNCTION_MAP)} tools in {len(TOOL_GROUPS)} groups", ""]
    for group_name in sorted(TOOL_GROUPS):
        tool_names = sorted(TOOL_GROUPS[group_name].keys())
        lines.append(f"- {group_name}: {len(tool_names)}")
        if tool_names:
            preview = ", ".join(tool_names[:8])
            suffix = " ..." if len(tool_names) > 8 else ""
            lines.append(f"  {preview}{suffix}")
    return "\n".join(lines)


async def get_context_snapshot(chat_id: int) -> str:
    """Return current working context snapshot for a chat."""
    payload = inspect_context(chat_id)
    if not payload:
        return "Context: empty"

    lines = [
        f"context.updated_at={payload['updated_at']}",
        f"context.last_target_chat_id={payload['last_target_chat_id']}",
        f"context.last_message_id={payload['last_message_id']}",
        f"context.last_command_message_id={payload.get('last_command_message_id')}",
        f"context.pending_clarification={'yes' if payload.get('pending_clarification') else 'no'}",
        f"context.last_user_command={payload['last_user_command']}",
        f"context.last_response={payload['last_response']}",
        "context.recent_tools:",
    ]
    recent_tools = payload.get("recent_tools", [])
    if not recent_tools:
        lines.append("- none")
    else:
        for item in recent_tools[-5:]:
            lines.append(f"- {item['tool']} | args={item['args']} | result={item['result']}")
    return "\n".join(lines)


async def get_runtime_health_report() -> str:
    """Return a consolidated runtime health report."""
    from core.validate_architecture import run_all_validations

    checks = []

    try:
        run_all_validations()
        checks.append(("architecture", True, "registry/schema/router checks passed"))
    except Exception as e:
        checks.append(("architecture", False, str(e)))

    try:
        scheduler_running = bool(getattr(scheduler, "running", False))
        scheduled_jobs = len(scheduler.get_jobs())
        checks.append(("scheduler", scheduler_running, f"running={scheduler_running}, jobs={scheduled_jobs}"))
    except Exception as e:
        checks.append(("scheduler", False, str(e)))

    active_model = None
    model_getter = getattr(assistant_api, "current_model_ref", None)
    if callable(model_getter):
        try:
            active_model = model_getter()
        except Exception:
            active_model = None
    checks.append(
        (
            "llm_runtime",
            bool(getattr(assistant_api, "openai_client", None)),
            f"model={active_model or 'unset'}",
        )
    )

    try:
        bound = (
            messaging_api.client is not None
            and assistant_api.client is messaging_api.client
            and google_drive_service.client is messaging_api.client
            and forwarder_service.client is messaging_api.client
        )
        checks.append(("service_bindings", bound, f"bound={bound}"))
    except Exception as e:
        checks.append(("service_bindings", False, str(e)))

    db_files = ["bot_memory.db", "channel_schedules.db", "scheduled_tasks.db"]
    missing = [name for name in db_files if not os.path.exists(os.path.join(PROJECT_ROOT, name))]
    checks.append(("db_files", not missing, "missing: " + ", ".join(missing) if missing else "all present"))

    all_ok = all(status for _, status, _ in checks)
    lines = [f"Health: {'OK' if all_ok else 'DEGRADED'}", ""]
    for name, status, detail in checks:
        lines.append(f"- {name}: {'OK' if status else 'FAIL'} ({detail})")
    return "\n".join(lines)


TOOL_FUNCTIONS = {
    "run_architecture_checks": run_architecture_checks,
    "list_tool_inventory": list_tool_inventory,
    "get_context_snapshot": get_context_snapshot,
    "get_runtime_health_report": get_runtime_health_report,
}

__all__ = [
    "run_architecture_checks",
    "list_tool_inventory",
    "get_context_snapshot",
    "get_runtime_health_report",
    "TOOL_FUNCTIONS",
]
