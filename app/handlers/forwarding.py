"""Channel forwarding command handlers (/fwd)."""

import re

from telethon import events

from agents.schedule.tools import sync_all_schedules
from app.runtime import AppRuntime
from core.command_helpers import (
    _canonicalize_fwd_command,
    _parse_fwd_request_deterministic,
    _safe_split,
    _sanitize_fwd_llm_output,
)
from infrastructure.text.encoding import normalize_user_text


def register_forwarding_handlers(runtime: AppRuntime) -> None:
    """Register forwarding command handlers."""
    client = runtime.client

    async def generate_fwd_command(user_request: str):
        system_prompt = """You convert user text into EXACTLY one forwarding command.

Allowed outputs only:
- !addchannel <channel> <limit> <HH:MM> [keyword]
- !listchannels
- !deactivate <channel>
- !activate <channel>
- !removechannel <channel>
- !bringfrom <channel> <limit> [keyword]
- INVALID

Hard rules:
1) Output one line only. No markdown, no explanation.
2) If intent is unclear or required fields are missing, output INVALID.
3) Remove @ from channel names.
4) Limit must be 1..10.
5) Time must be HH:MM 24-hour.
6) For multiple keywords, join with + (example: discount+offer).
7) "one message", "a message", "single message" => limit 1.

Examples:
User: list all channels
Output: !listchannels

User: pause @mychannel
Output: !deactivate mychannel

User: resume mychannel
Output: !activate mychannel

User: remove @mychannel
Output: !removechannel mychannel

User: add @mychannel at 8am with 5 messages
Output: !addchannel mychannel 5 08:00

User: fetch one message from @mychannel with keyword discount
Output: !bringfrom mychannel 1 discount

User: fetch from @mychannel about discount and offer
Output: !bringfrom mychannel 5 discount+offer
"""

        try:
            response = runtime.openai_client.chat.completions.create(
                model=runtime.current_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_request},
                ],
                max_tokens=80,
                temperature=0,
            )
            raw = response.choices[0].message.content or ""
            return _sanitize_fwd_llm_output(raw)
        except Exception as e:
            print(f"Error generating command: {e}")
            return None

    async def execute_fwd_command(event, command_str: str, chat_id: int) -> str:
        from infrastructure.persistence.channel_models import ChannelSchedule, get_db

        normalized = _canonicalize_fwd_command(command_str)
        if not normalized:
            return "[error] Could not parse forwarding command."

        parts = _safe_split(normalized)
        if not parts:
            return "[error] Empty forwarding command."

        cmd = parts[0].lower()
        args = parts[1:]

        if cmd == "!addchannel":
            if len(args) < 3:
                return "[error] Usage: /fwd add @channel at HH:MM with N messages"
            channel = args[0].replace("@", "")
            try:
                limit = max(1, min(10, int(args[1])))
            except ValueError:
                return "[error] Invalid message limit."
            fetch_time = args[2]
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", fetch_time):
                return "[error] Invalid time format. Use HH:MM (24h)."
            keyword = args[3] if len(args) > 3 else None

            db = get_db()
            channel_obj = ChannelSchedule(
                target_group=str(chat_id),
                channel_name=channel,
                fetch_time=fetch_time,
                msg_limit=limit,
                last_msg_id=0,
                is_active=True,
                keyword=keyword,
            )
            db.add(channel_obj)
            db.commit()
            db.close()
            sync_all_schedules()

            kw_note = f" (keyword: {keyword})" if keyword else ""
            return f"[ok] Added @{channel} at {fetch_time} ({limit} msgs){kw_note}"

        if cmd == "!listchannels":
            db = get_db()
            channels = db.query(ChannelSchedule).filter_by(target_group=str(chat_id)).all()
            db.close()

            if not channels:
                return "No channels configured."

            text_out = f"Channels ({len(channels)}/10):\n\n"
            for ch in channels:
                status = "[ON]" if ch.is_active else "[OFF]"
                kw_note = f"  [keyword: {ch.keyword}]" if ch.keyword else ""
                text_out += f"{status} @{ch.channel_name} @ {ch.fetch_time} ({ch.msg_limit} msgs){kw_note}\n"
            return text_out

        if cmd == "!deactivate":
            if len(args) < 1:
                return "[error] Missing channel for deactivate."
            channel = args[0].replace("@", "")
            db = get_db()
            ch = db.query(ChannelSchedule).filter_by(
                channel_name=channel,
                target_group=str(chat_id),
            ).first()
            if ch:
                ch.is_active = False
                db.commit()
                sync_all_schedules()
                db.close()
                return f"[ok] @{channel} is now [OFF]"
            db.close()
            return f"@{channel} not found"

        if cmd == "!activate":
            if len(args) < 1:
                return "[error] Missing channel for activate."
            channel = args[0].replace("@", "")
            db = get_db()
            ch = db.query(ChannelSchedule).filter_by(
                channel_name=channel,
                target_group=str(chat_id),
            ).first()
            if ch:
                ch.is_active = True
                db.commit()
                sync_all_schedules()
                db.close()
                return f"[ok] @{channel} is now [ON]"
            db.close()
            return f"@{channel} not found"

        if cmd == "!removechannel":
            if len(args) < 1:
                return "[error] Missing channel for remove."
            channel = args[0].replace("@", "")
            db = get_db()
            ch = db.query(ChannelSchedule).filter_by(
                channel_name=channel,
                target_group=str(chat_id),
            ).first()
            if ch:
                db.delete(ch)
                db.commit()
                sync_all_schedules()
                db.close()
                return f"[ok] Removed @{channel}"
            db.close()
            return f"@{channel} not found"

        if cmd == "!bringfrom":
            if len(args) < 2:
                return "[error] Usage: /fwd fetch from @channel with N messages"
            channel = args[0].replace("@", "")
            try:
                limit = max(1, min(10, int(args[1])))
            except ValueError:
                return "[error] Invalid message limit."
            keyword = args[2] if len(args) > 2 else None
            keywords = keyword.split("+") if keyword else []

            try:
                channel_entity = await client.get_entity(channel)
            except Exception:
                return f"Cannot find @{channel}"

            target_entity = await client.get_entity(chat_id)
            fetch_window = limit if not keywords else min(max(limit * 20, 50), 200)
            messages = await client.get_messages(channel_entity, limit=fetch_window)

            if not messages:
                return f"No messages in @{channel}"

            if keywords:
                filtered = []
                for msg in messages:
                    if msg.text:
                        for kw in keywords:
                            if kw.lower() in msg.text.lower():
                                filtered.append(msg)
                                break
                messages = filtered
                if messages:
                    messages = messages[:limit]
            else:
                messages = messages[:limit]

            if not messages:
                return f"No messages match keyword in @{channel}"

            messages = sorted(messages, key=lambda m: m.id)
            count = 0
            for msg in messages:
                if msg.text or msg.media:
                    await client.forward_messages(target_entity, msg)
                    count += 1

            kw_note = f" (keyword: {keyword})" if keyword else ""
            return f"[ok] Forwarded {count} from @{channel}{kw_note}"

        return "[error] Unsupported forwarding action."

    @client.on(events.NewMessage(pattern=r"^[/.]fwd (.+)$", outgoing=True))
    async def handle_fwd_command(event):
        user_request = event.pattern_match.group(1).strip()

        async with client.action(event.chat_id, "typing"):
            try:
                processing = await event.reply("[working] Processing...")
                llm_calls = 0
                route_used = "deterministic"

                command_str = _parse_fwd_request_deterministic(user_request)
                if not command_str:
                    if not runtime.current_model:
                        await processing.edit(
                            "[error] Could not parse request deterministically.\n"
                            "Set a model for LLM fallback:\n"
                            "`/openrouter <model>` or `/groq <model>` or `/mistral <model>`"
                        )
                        return
                    route_used = "llm_fallback"
                    llm_calls = 1
                    llm_command = await generate_fwd_command(user_request)
                    if (llm_command or "").strip().upper().startswith("INVALID"):
                        await processing.edit(
                            "[error] Forwarding request is ambiguous.\n"
                            "Try one of:\n"
                            "`/fwd list channels`\n"
                            "`/fwd add @channel at 08:00 with 5 messages`\n"
                            "`/fwd fetch one message from @channel with keyword discount`"
                        )
                        return
                    command_str = _canonicalize_fwd_command(llm_command or "")

                if not command_str:
                    await processing.edit(
                        "[error] Could not understand forwarding request.\n"
                        "Try examples:\n"
                        "`/fwd list channels`\n"
                        "`/fwd add @channel at 08:00 with 5 messages`\n"
                        "`/fwd fetch from @channel with 3 messages`"
                    )
                    return

                await processing.edit("[working] Executing forwarding action...")
                result = await execute_fwd_command(event, command_str, event.chat_id)
                result = normalize_user_text(result)
                if not result:
                    result = "[error] Could not execute forwarding action."

                shown_command = command_str if len(command_str) <= 120 else command_str[:117] + "..."
                await processing.edit(
                    f"{result}\n\n(diag: route={route_used} llm={llm_calls} run={shown_command})"
                )

            except Exception as e:
                await event.reply(f"[error] {str(e)}")

