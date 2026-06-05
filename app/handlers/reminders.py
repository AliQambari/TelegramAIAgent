"""Deterministic reminder commands built on the shared scheduler."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional, Tuple

from telethon import events

from app.runtime import AppRuntime
from infrastructure.scheduling.runtime import cancel_task, get_scheduled_tasks, schedule_task
from services.telegram.messaging_api import send_message


_DURATION_RE = re.compile(
    r"^(?:me\s+)?in\s+(?P<count>\d+)\s*(?P<unit>minute|minutes|min|mins|hour|hours|hr|hrs|day|days)\s+(?:to|about)\s+(?P<text>.+)$",
    re.IGNORECASE,
)
_TODAY_TOMORROW_RE = re.compile(
    r"^(?:me\s+)?(?P<day>today|tomorrow)\s+at\s+(?P<time>\d{1,2}(?::\d{2})?)\s+(?:to|about)\s+(?P<text>.+)$",
    re.IGNORECASE,
)
_AT_TIME_RE = re.compile(
    r"^(?:me\s+)?at\s+(?P<time>\d{1,2}(?::\d{2})?)\s+(?:to|about)\s+(?P<text>.+)$",
    re.IGNORECASE,
)
_ISO_LIKE_RE = re.compile(
    r"^(?:me\s+)?(?P<date>\d{4}-\d{2}-\d{2})[ T](?P<time>\d{1,2}:\d{2})\s+(?:to|about)\s+(?P<text>.+)$",
    re.IGNORECASE,
)


def _parse_hhmm(value: str) -> Optional[Tuple[int, int]]:
    parts = value.split(":", 1)
    try:
        hour = int(parts[0])
        minute = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour, minute


def parse_reminder_request(text: str, now: Optional[datetime] = None) -> Tuple[Optional[datetime], str, str]:
    """Return (run_time, reminder_text, error)."""
    raw = (text or "").strip()
    if not raw:
        return None, "", reminder_usage()

    base_now = now or datetime.now()

    match = _DURATION_RE.match(raw)
    if match:
        count = int(match.group("count"))
        unit = match.group("unit").lower()
        if unit.startswith("min"):
            delta = timedelta(minutes=count)
        elif unit.startswith(("hour", "hr")):
            delta = timedelta(hours=count)
        else:
            delta = timedelta(days=count)
        return base_now + delta, match.group("text").strip(), ""

    match = _TODAY_TOMORROW_RE.match(raw)
    if match:
        parsed_time = _parse_hhmm(match.group("time"))
        if not parsed_time:
            return None, "", "[error] Invalid time. Use HH:MM, for example 09:30."
        hour, minute = parsed_time
        date_value = base_now.date()
        if match.group("day").lower() == "tomorrow":
            date_value += timedelta(days=1)
        run_time = datetime.combine(date_value, datetime.min.time()).replace(hour=hour, minute=minute)
        if run_time <= base_now and match.group("day").lower() == "today":
            return None, "", "[error] That time already passed today. Use tomorrow or a future date."
        return run_time, match.group("text").strip(), ""

    match = _AT_TIME_RE.match(raw)
    if match:
        parsed_time = _parse_hhmm(match.group("time"))
        if not parsed_time:
            return None, "", "[error] Invalid time. Use HH:MM, for example 21:00."
        hour, minute = parsed_time
        run_time = datetime.combine(base_now.date(), datetime.min.time()).replace(hour=hour, minute=minute)
        if run_time <= base_now:
            run_time += timedelta(days=1)
        return run_time, match.group("text").strip(), ""

    match = _ISO_LIKE_RE.match(raw)
    if match:
        try:
            run_time = datetime.fromisoformat(f"{match.group('date')}T{match.group('time')}")
        except ValueError:
            return None, "", "[error] Invalid datetime. Use YYYY-MM-DD HH:MM."
        if run_time <= base_now:
            return None, "", "[error] Reminder time must be in the future."
        return run_time, match.group("text").strip(), ""

    return None, "", reminder_usage()


def reminder_usage() -> str:
    return (
        "Reminder usage:\n"
        "`/remind in 30 minutes to stretch`\n"
        "`/remind in 2 hours to check invoices`\n"
        "`/remind tomorrow at 09:00 to call Ali`\n"
        "`/remind at 21:00 to review notes`\n"
        "`/remind 2026-06-10 14:30 to send report`\n"
        "`/reminders` to list\n"
        "`/reminder cancel <task_id>` to cancel\n"
        "`/reminder snooze <task_id> 10 minutes` to postpone"
    )


def _format_run_time(run_time: datetime) -> str:
    return run_time.strftime("%Y-%m-%d %H:%M")


def _find_task(job_id: str) -> Optional[dict]:
    for task in get_scheduled_tasks():
        if task.get("id") == job_id:
            return task
    return None


async def _schedule_reminder(chat_id: int, reminder_text: str, run_time: datetime) -> str:
    message = f"Reminder: {reminder_text}"
    job_id = await schedule_task(send_message, run_time, chat_id=chat_id, message=message)
    return (
        "[ok] Reminder saved\n"
        f"time={_format_run_time(run_time)}\n"
        f"task_id={job_id}\n"
        f"text={reminder_text}"
    )


def _format_tasks() -> str:
    tasks = get_scheduled_tasks()
    reminder_tasks = [
        task
        for task in tasks
        if task.get("func") == "send_message"
        and str(task.get("kwargs", {}).get("message", "")).startswith("Reminder:")
    ]
    if not reminder_tasks:
        return "No reminders."

    lines = ["Reminders:"]
    for task in reminder_tasks:
        kwargs = task.get("kwargs", {})
        message = str(kwargs.get("message", "")).replace("Reminder:", "", 1).strip()
        lines.append(f"- `{task['id']}` at {task['next_run']} -> {message}")
    lines.append("\nCancel: `/reminder cancel <task_id>`")
    lines.append("Snooze: `/reminder snooze <task_id> 10 minutes`")
    return "\n".join(lines)


def _parse_snooze_duration(raw: str) -> Optional[timedelta]:
    match = re.match(
        r"^\s*(?P<count>\d+)\s*(?P<unit>minute|minutes|min|mins|hour|hours|hr|hrs|day|days)\s*$",
        raw or "",
        re.IGNORECASE,
    )
    if not match:
        return None
    count = int(match.group("count"))
    unit = match.group("unit").lower()
    if unit.startswith("min"):
        return timedelta(minutes=count)
    if unit.startswith(("hour", "hr")):
        return timedelta(hours=count)
    return timedelta(days=count)


def register_reminder_handlers(runtime: AppRuntime) -> None:
    """Register deterministic reminder shortcuts."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"^/(?:remind|reminder)\s+(.+)$", outgoing=True))
    async def remind_command(event):
        args = (event.pattern_match.group(1) or "").strip()
        lowered = args.lower()

        if lowered in {"help", "usage"}:
            await event.reply(reminder_usage())
            return

        cancel_match = re.match(r"^cancel\s+(\S+)$", args, re.IGNORECASE)
        if cancel_match:
            job_id = cancel_match.group(1)
            try:
                cancel_task(job_id)
                await event.reply(f"[ok] Canceled reminder `{job_id}`")
            except Exception as exc:
                await event.reply(f"[error] Could not cancel reminder: {exc}")
            return

        snooze_match = re.match(r"^snooze\s+(\S+)\s+(.+)$", args, re.IGNORECASE)
        if snooze_match:
            job_id = snooze_match.group(1)
            delta = _parse_snooze_duration(snooze_match.group(2))
            if not delta:
                await event.reply("[error] Use: `/reminder snooze <task_id> 10 minutes`")
                return
            task = _find_task(job_id)
            if not task:
                await event.reply(f"[error] Reminder `{job_id}` not found.")
                return
            kwargs = task.get("kwargs", {})
            message = str(kwargs.get("message", ""))
            if not message.startswith("Reminder:"):
                await event.reply(f"[error] Task `{job_id}` is not a reminder.")
                return
            reminder_text = message.replace("Reminder:", "", 1).strip()
            try:
                cancel_task(job_id)
                run_time = datetime.now() + delta
                await event.reply(await _schedule_reminder(int(event.chat_id), reminder_text, run_time))
            except Exception as exc:
                await event.reply(f"[error] Could not snooze reminder: {exc}")
            return

        run_time, reminder_text, error = parse_reminder_request(args)
        if error:
            await event.reply(error)
            return
        if not reminder_text:
            await event.reply("[error] Reminder text is empty.")
            return

        await event.reply(await _schedule_reminder(int(event.chat_id), reminder_text, run_time))

    @client.on(events.NewMessage(pattern=r"^/reminders$", outgoing=True))
    async def reminders_command(event):
        await event.reply(_format_tasks())

