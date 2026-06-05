"""Document export command handlers (/docx, /pdf, /export)."""

from __future__ import annotations

import re
from typing import Optional, Tuple

from telethon import events

from app.runtime import AppRuntime
from services.documents.export_service import (
    create_docx_export,
    create_pdf_export,
    normalize_messages,
    remove_export_file,
)


MAX_EXPORT_MESSAGES = 300


def parse_export_request(command: str, args: str) -> Tuple[str, int, bool, str]:
    """Return (format, limit, use_reply_only, title)."""
    raw = (args or "").strip()
    fmt = command.lower()

    if fmt == "export":
        fmt_match = re.search(r"\b(pdf|docx)\b", raw, flags=re.IGNORECASE)
        fmt = fmt_match.group(1).lower() if fmt_match else "docx"

    limit = 1
    use_reply_only = True
    title = "Telegram Export"

    limit_match = re.search(r"\blast\s+(\d+)\b", raw, flags=re.IGNORECASE)
    if limit_match:
        limit = max(1, min(MAX_EXPORT_MESSAGES, int(limit_match.group(1))))
        use_reply_only = False
        title = f"Telegram Last {limit} Messages"
    elif re.search(r"\bchat\b|\bmessages\b|\bhistory\b", raw, flags=re.IGNORECASE):
        limit = 50
        use_reply_only = False
        title = "Telegram Chat Export"

    title_match = re.search(r"\btitle\s+(.+)$", raw, flags=re.IGNORECASE)
    if title_match:
        title = title_match.group(1).strip()[:80] or title

    return fmt, limit, use_reply_only, title


def register_document_export_handlers(runtime: AppRuntime) -> None:
    """Register document export commands."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"^/(docx|pdf|export)(.*)$", outgoing=True))
    async def export_command(event):
        command = event.pattern_match.group(1)
        args = event.pattern_match.group(2) or ""
        fmt, limit, use_reply_only, title = parse_export_request(command, args)

        status = await event.reply(f"[working] Creating {fmt.upper()} export...")
        export_path: Optional[str] = None

        try:
            if use_reply_only and event.reply_to:
                reply_msg = await event.get_reply_message()
                messages = [reply_msg] if reply_msg else []
                title = title if title != "Telegram Export" else f"Telegram Message {reply_msg.id}"
            else:
                fetch_limit = limit
                messages = await client.get_messages(event.chat_id, limit=fetch_limit)
                messages = list(reversed(messages))

            records = normalize_messages(messages)
            if not records:
                await status.edit("[error] No messages found to export.")
                return

            if fmt == "pdf":
                export_path = create_pdf_export(records, title)
            else:
                export_path = create_docx_export(records, title)

            await client.send_file(
                event.chat_id,
                export_path,
                force_document=True,
                caption=f"{fmt.upper()} export: {len(records)} message(s)",
                reply_to=event.id,
            )
            await status.edit("[ok] Export sent.")
        except Exception as exc:
            await status.edit(f"[error] Export failed: {exc}")
        finally:
            remove_export_file(export_path)

