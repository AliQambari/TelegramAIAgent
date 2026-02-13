"""Scheduling tools and channel-forwarding schedule operations."""

from datetime import datetime
from typing import Awaitable, Callable, Dict, Optional

from services.channel_forwarding import forwarder_service as channel_forwarder
from services.channel_forwarding.forwarder_service import (
    activate_channel_schedule,
    add_channel_schedule,
    deactivate_channel_schedule,
    fetch_from_channel,
    get_channel_schedule_details,
    list_channel_schedules,
    remove_channel_schedule,
    sync_all_schedules,
)
from infrastructure.scheduling.runtime import cancel_task, get_scheduled_tasks, schedule_recurring_task, schedule_task

ToolCallable = Callable[..., Awaitable[str]]
_function_map: Dict[str, ToolCallable] = {}


def set_function_map(function_map: Dict[str, ToolCallable]) -> None:
    """Bind function map so scheduled jobs can resolve tool names safely."""
    global _function_map
    _function_map = function_map


def initialize_channel_forwarder(telegram_client, scheduler_instance) -> None:
    """Attach runtime client/scheduler to channel_forwarder."""
    channel_forwarder.client = telegram_client
    channel_forwarder.scheduler = scheduler_instance


async def schedule_action(
    action_name: str,
    run_time_str: str,
    action_kwargs: Optional[dict] = None,
) -> str:
    """Schedule a one-time action to run at a specific ISO timestamp."""
    try:
        run_time = datetime.fromisoformat(run_time_str)
        if action_name not in _function_map:
            return f"Action {action_name} not found"

        kwargs = action_kwargs or {}
        job_id = await schedule_task(_function_map[action_name], run_time, **kwargs)
        return f"Scheduled {action_name} for {run_time}. Job ID: {job_id}"
    except Exception as e:
        return f"Error scheduling: {str(e)}"


async def schedule_recurring_action(
    action_name: str,
    hour: int,
    minute: int,
    action_kwargs: Optional[dict] = None,
) -> str:
    """Schedule a daily recurring action."""
    try:
        if action_name not in _function_map:
            return f"Action {action_name} not found"

        kwargs = action_kwargs or {}
        job_id = await schedule_recurring_task(
            _function_map[action_name],
            hour,
            minute,
            **kwargs,
        )
        return f"Scheduled daily {action_name} at {hour:02d}:{minute:02d}. Job ID: {job_id}"
    except Exception as e:
        return f"Error scheduling: {str(e)}"


async def list_scheduled_tasks() -> str:
    """List all scheduled tasks with key details."""
    try:
        tasks = get_scheduled_tasks()
        if not tasks:
            return "No scheduled tasks"

        result = "Scheduled Tasks:\n\n"
        for task in tasks:
            result += f"- {task['func']}\n"
            result += f"   ID: {task['id']}\n"
            result += f"   Run at: {task['next_run']}\n"

            if task["kwargs"]:
                result += "   Parameters:\n"
                for key, value in task["kwargs"].items():
                    value_text = str(value)
                    if len(value_text) > 50:
                        value_text = value_text[:47] + "..."
                    result += f"      {key}: {value_text}\n"

            result += "\n"

        return result.strip()
    except Exception as e:
        return f"Error listing tasks: {str(e)}"


async def cancel_scheduled_task(job_id: str) -> str:
    """Cancel a scheduled task by ID."""
    try:
        cancel_task(job_id)
        return f"Canceled task {job_id}"
    except Exception as e:
        return f"Error canceling task: {str(e)}"


TOOL_FUNCTIONS = {
    "schedule_action": schedule_action,
    "schedule_recurring_action": schedule_recurring_action,
    "list_scheduled_tasks": list_scheduled_tasks,
    "cancel_scheduled_task": cancel_scheduled_task,
    "add_channel_schedule": add_channel_schedule,
    "list_channel_schedules": list_channel_schedules,
    "remove_channel_schedule": remove_channel_schedule,
    "activate_channel_schedule": activate_channel_schedule,
    "deactivate_channel_schedule": deactivate_channel_schedule,
    "fetch_from_channel": fetch_from_channel,
    "get_channel_schedule_details": get_channel_schedule_details,
}


__all__ = [
    "set_function_map",
    "initialize_channel_forwarder",
    "schedule_action",
    "schedule_recurring_action",
    "list_scheduled_tasks",
    "cancel_scheduled_task",
    "add_channel_schedule",
    "list_channel_schedules",
    "remove_channel_schedule",
    "activate_channel_schedule",
    "deactivate_channel_schedule",
    "fetch_from_channel",
    "get_channel_schedule_details",
    "sync_all_schedules",
    "TOOL_FUNCTIONS",
]
