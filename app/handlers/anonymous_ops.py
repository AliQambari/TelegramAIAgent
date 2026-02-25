"""Anonymous relay command handlers (/anon, /unreadchats, /fetch, /send, /reply)."""

from typing import Any, Dict, Optional, Union

from telethon import events

from app.runtime import AppRuntime
from infrastructure.text.encoding import normalize_user_text


DEFAULT_FETCH_LIMIT = 20
MAX_FETCH_LIMIT = 100
MAX_UNREAD_CHAT_LIMIT = 100


_CONTROL_TO_TARGET: Dict[int, int] = {}
_TARGET_TO_CONTROL: Dict[int, int] = {}


def _coerce_chat_ref(value: str) -> Union[int, str]:
    raw = (value or "").strip()
    if not raw:
        return raw
    if raw.lstrip("-").isdigit():
        return int(raw)
    return raw


def _clamp_limit(raw: Optional[str], default_value: int, max_value: int) -> int:
    if not raw:
        return default_value
    try:
        parsed = int(raw)
    except ValueError:
        return default_value
    return max(1, min(max_value, parsed))


def _entity_name(entity: Any) -> str:
    title = getattr(entity, "title", None)
    if title:
        return title
    first_name = getattr(entity, "first_name", "") or ""
    last_name = getattr(entity, "last_name", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    if full_name:
        return full_name
    username = getattr(entity, "username", None)
    if username:
        return f"@{username}"
    return str(getattr(entity, "id", "unknown"))


async def _resolve_target(client, chat_ref: str):
    coerced = _coerce_chat_ref(chat_ref)
    entity = await client.get_entity(coerced)
    return entity, int(getattr(entity, "id", coerced))


async def _sender_label(message) -> str:
    sender = getattr(message, "sender", None)
    if sender is None:
        try:
            sender = await message.get_sender()
        except Exception:
            sender = None
    if sender is None:
        return "unknown"
    username = getattr(sender, "username", None)
    if username:
        return f"@{username}"
    return _entity_name(sender)


async def _format_message_line(message, chat_id: int) -> str:
    sender = await _sender_label(message)
    text = (getattr(message, "message", None) or getattr(message, "raw_text", None) or "").strip()
    if not text:
        text = "[media with no caption]" if getattr(message, "media", None) else "[empty]"
    if len(text) > 700:
        text = text[:697] + "..."
    return (
        f"[chat:`{chat_id}` msg:`{message.id}` from:{sender}]\n"
        f"{normalize_user_text(text)}\n"
        f"`/reply {chat_id} {message.id} <text>`\n"
        f"`/send {chat_id} <text>`"
    )


def _is_voice_or_audio_message(message) -> bool:
    return bool(getattr(message, "voice", None) or getattr(message, "audio", None))


async def _collect_unread_messages(client, target_chat_id: int, limit: int):
    entity = await client.get_entity(target_chat_id)
    matching_dialog = None
    async for dialog in client.iter_dialogs(limit=600):
        dialog_entity_id = int(getattr(dialog.entity, "id", 0))
        if dialog_entity_id == target_chat_id:
            matching_dialog = dialog
            break

    if matching_dialog is None:
        return entity, None, "[error] Chat not found in current dialog list."

    unread_count = int(getattr(matching_dialog, "unread_count", 0) or 0)
    if unread_count <= 0:
        return entity, [], None

    read_inbox_max_id = int(getattr(matching_dialog.dialog, "read_inbox_max_id", 0) or 0)
    fetch_window = min(max(limit * 10, unread_count * 3, 50), 1000)
    messages = await client.get_messages(entity, limit=fetch_window)
    unread_messages = [
        msg
        for msg in messages
        if not getattr(msg, "out", False) and int(getattr(msg, "id", 0)) > read_inbox_max_id
    ]
    return entity, unread_messages[:limit], None


def register_anonymous_handlers(runtime: AppRuntime) -> None:
    """Register deterministic anonymous relay command family."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"^/(?:anon|anonymous)\s+on\s+(.+)$", outgoing=True))
    async def anon_on_command(event):
        target_ref = (event.pattern_match.group(1) or "").strip()
        if not target_ref:
            await event.reply("[error] Usage: /anon on <chat_id>")
            return

        try:
            entity, target_chat_id = await _resolve_target(client, target_ref)
            control_chat_id = int(event.chat_id)

            if target_chat_id == control_chat_id:
                await event.reply("[error] Control chat and target chat cannot be the same.")
                return

            existing_control = _TARGET_TO_CONTROL.get(target_chat_id)
            if existing_control and existing_control != control_chat_id:
                await event.reply(
                    f"[error] Target chat is already bound to control chat {existing_control}."
                )
                return

            previous_target = _CONTROL_TO_TARGET.get(control_chat_id)
            if previous_target and previous_target != target_chat_id:
                _TARGET_TO_CONTROL.pop(previous_target, None)

            _CONTROL_TO_TARGET[control_chat_id] = target_chat_id
            _TARGET_TO_CONTROL[target_chat_id] = control_chat_id

            await event.reply(
                "[ok] Anonymous relay ON\n"
                f"control_chat_id={control_chat_id}\n"
                f"target_chat_id={target_chat_id}\n"
                f"target={_entity_name(entity)}"
            )
        except Exception as e:
            await event.reply(f"[error] Could not enable relay: {normalize_user_text(str(e))}")

    @client.on(events.NewMessage(pattern=r"^/(?:anon|anonymous)\s+off$", outgoing=True))
    async def anon_off_command(event):
        control_chat_id = int(event.chat_id)
        target_chat_id = _CONTROL_TO_TARGET.pop(control_chat_id, None)
        if target_chat_id is None:
            await event.reply("Anonymous relay is already OFF.")
            return
        _TARGET_TO_CONTROL.pop(target_chat_id, None)
        await event.reply(
            "[ok] Anonymous relay OFF\n"
            f"control_chat_id={control_chat_id}\n"
            f"target_chat_id={target_chat_id}"
        )

    @client.on(events.NewMessage(pattern=r"^/unreadchats(?:\s+(\d+))?$", outgoing=True))
    async def unread_chats_command(event):
        limit = _clamp_limit(event.pattern_match.group(1), default_value=20, max_value=MAX_UNREAD_CHAT_LIMIT)
        scan_limit = min(max(limit * 10, 120), 600)

        rows = []
        async for dialog in client.iter_dialogs(limit=scan_limit):
            unread = int(getattr(dialog, "unread_count", 0) or 0)
            if unread <= 0:
                continue
            entity = dialog.entity
            rows.append(
                (
                    int(getattr(entity, "id", 0)),
                    unread,
                    _entity_name(entity),
                )
            )
            if len(rows) >= limit:
                break

        if not rows:
            await event.reply("No unread chats.")
            return

        lines = ["Unread chats:"]
        for chat_id, unread, name in rows:
            lines.append(f"- chat_id=`{chat_id}` unread={unread} name={name}")
            lines.append(f"  `/anon on {chat_id}`  |  `/fetch {chat_id}`")
        await event.reply("\n".join(lines))

    @client.on(events.NewMessage(pattern=r"^/fetch\s+(\S+)(?:\s+(\d+))?$", outgoing=True))
    async def fetch_unread_command(event):
        chat_ref = (event.pattern_match.group(1) or "").strip()
        limit = _clamp_limit(event.pattern_match.group(2), default_value=DEFAULT_FETCH_LIMIT, max_value=MAX_FETCH_LIMIT)
        if not chat_ref:
            await event.reply("[error] Usage: /fetch <chat_id> [limit]")
            return

        try:
            _, target_chat_id = await _resolve_target(client, chat_ref)
            entity, unread_messages, error_text = await _collect_unread_messages(
                client, target_chat_id, limit
            )
            if error_text:
                await event.reply(error_text)
                return
            if not unread_messages:
                await event.reply(f"No unread messages in chat {target_chat_id}.")
                return

            await event.reply(f"Unread messages from chat `{target_chat_id}` ({_entity_name(entity)}):")
            for msg in unread_messages:
                if _is_voice_or_audio_message(msg):
                    try:
                        await client.forward_messages(event.chat_id, msg)
                    except Exception:
                        # Fall back to text footer only if media forward fails.
                        pass
                await event.reply(await _format_message_line(msg, target_chat_id))
        except Exception as e:
            await event.reply(f"[error] Fetch failed: {normalize_user_text(str(e))}")

    @client.on(events.NewMessage(pattern=r"^/send\s+(\S+)\s+([\s\S]+)$", outgoing=True))
    async def send_command(event):
        chat_ref = (event.pattern_match.group(1) or "").strip()
        text = (event.pattern_match.group(2) or "").strip()
        if not chat_ref or not text:
            await event.reply("[error] Usage: /send <chat_id> <text>")
            return

        try:
            entity, target_chat_id = await _resolve_target(client, chat_ref)
            sent = await client.send_message(entity, text)
            await event.reply(
                "[ok] Message sent\n"
                f"chat_id={target_chat_id}\n"
                f"message_id={sent.id}"
            )
        except Exception as e:
            await event.reply(f"[error] Send failed: {normalize_user_text(str(e))}")

    @client.on(events.NewMessage(pattern=r"^/reply\s+(\S+)\s+(\d+)\s+([\s\S]+)$", outgoing=True))
    async def reply_command(event):
        chat_ref = (event.pattern_match.group(1) or "").strip()
        message_id_raw = (event.pattern_match.group(2) or "").strip()
        text = (event.pattern_match.group(3) or "").strip()
        if not chat_ref or not message_id_raw or not text:
            await event.reply("[error] Usage: /reply <chat_id> <msg_id> <text>")
            return

        try:
            reply_to = int(message_id_raw)
            entity, target_chat_id = await _resolve_target(client, chat_ref)
            sent = await client.send_message(entity, text, reply_to=reply_to)
            await event.reply(
                "[ok] Reply sent\n"
                f"chat_id={target_chat_id}\n"
                f"message_id={sent.id}\n"
                f"reply_to={reply_to}"
            )
        except Exception as e:
            await event.reply(f"[error] Reply failed: {normalize_user_text(str(e))}")

    @client.on(events.NewMessage(incoming=True))
    async def relay_incoming_message(event):
        target_chat_id = int(event.chat_id)
        control_chat_id = _TARGET_TO_CONTROL.get(target_chat_id)
        if not control_chat_id:
            return
        if getattr(event.message, "out", False):
            return
        try:
            if _is_voice_or_audio_message(event.message):
                try:
                    await client.forward_messages(control_chat_id, event.message)
                except Exception:
                    pass
            line = await _format_message_line(event.message, target_chat_id)
            await client.send_message(control_chat_id, line)
        except Exception:
            # Relay failures should not interrupt runtime loop.
            return
