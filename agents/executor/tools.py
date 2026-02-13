"""Cross-chat execution tools for contact-aware Telegram actions."""

import asyncio
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from services.telegram import messaging_api
from services.telegram.messaging_api import (
    pin_message,
    press_inline_button,
    search_contacts,
    send_message,
)

CONTACT_ROW_RE = re.compile(
    r"ID:\s*(-?\d+),\s*Name:\s*([^,\n]*)(?:,\s*Username:\s*@?([^,\n]+))?(?:,\s*Phone:\s*([^\n]+))?"
)
MAX_SEQUENCE_STEPS = 16


def _truncate(text: str, max_chars: int = 700) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def _is_error_text(result_text: str) -> bool:
    lowered = (result_text or "").strip().lower()
    return (
        lowered.startswith("error")
        or lowered.startswith("failed")
        or lowered.startswith("function")
        or "not found" in lowered
        or "no message with inline buttons" in lowered
        or "[error]" in lowered
    )


def _parse_contact_rows(raw: str) -> List[Dict[str, str]]:
    candidates: List[Dict[str, str]] = []
    for match in CONTACT_ROW_RE.finditer(raw):
        candidates.append(
            {
                "chat_id": match.group(1),
                "name": (match.group(2) or "").strip(),
                "username": (match.group(3) or "").strip(),
                "phone": (match.group(4) or "").strip(),
            }
        )
    return candidates


def _score_candidate(query: str, candidate: Dict[str, str]) -> int:
    q = query.lower().strip().lstrip("@")
    name = candidate.get("name", "").lower()
    username = candidate.get("username", "").lower()

    if q and username == q:
        return 120
    if q and name == q:
        return 100
    if q and username.startswith(q):
        return 80
    if q and name.startswith(q):
        return 70
    if q and q in username:
        return 60
    if q and q in name:
        return 50
    return 0


def _to_int(value: Any, default: int, min_value: int, max_value: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(max_value, parsed))


async def _resolve_contact(contact_query: str, strict: bool = False) -> Tuple[Optional[int], str]:
    query = (contact_query or "").strip()
    if not query:
        return None, "Missing contact_query."

    client = messaging_api.client
    if client is None:
        return None, "Telegram client is not initialized."

    if query.startswith("@"):
        try:
            entity = await client.get_entity(query)
            username = getattr(entity, "username", None)
            display = f"@{username}" if username else query
            return int(entity.id), f"Resolved {query} -> chat_id={entity.id} ({display})"
        except Exception as e:
            return None, f"Could not resolve username {query}: {e}"

    raw = await search_contacts(query)
    if "No contacts found" in raw:
        try:
            entity = await client.get_entity(query)
            return int(entity.id), f"Resolved {query} directly -> chat_id={entity.id}"
        except Exception:
            return None, raw

    candidates = _parse_contact_rows(raw)
    if not candidates:
        return None, f"Could not parse contact results for '{query}'. Raw: {raw}"

    ranked = sorted(candidates, key=lambda row: _score_candidate(query, row), reverse=True)
    top = ranked[0]

    if strict and len(ranked) > 1:
        top_score = _score_candidate(query, ranked[0])
        second_score = _score_candidate(query, ranked[1])
        if top_score == second_score:
            choices = []
            for row in ranked[:5]:
                username = f"@{row['username']}" if row.get("username") else "(no username)"
                choices.append(f"- {row['name']} | {username} | id={row['chat_id']}")
            return (
                None,
                "Multiple contacts matched. Please use @username or a more specific name:\n"
                + "\n".join(choices),
            )

    username = f"@{top['username']}" if top.get("username") else "(no username)"
    detail = f"Resolved '{query}' -> {top['name']} {username} (chat_id={top['chat_id']})"
    return int(top["chat_id"]), detail


async def _wait_for_incoming(
    *,
    client,
    entity,
    me_id: int,
    min_id: int,
    timeout_seconds: int,
    limit: int = 20,
):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        recent = await client.get_messages(entity, limit=limit)
        candidates = [
            msg
            for msg in recent
            if msg.id > min_id and msg.sender_id != me_id and (msg.message or msg.media)
        ]
        if candidates:
            return sorted(candidates, key=lambda item: item.id)[-1]
        await asyncio.sleep(1.0)
    return None


async def _latest_incoming(*, client, entity, me_id: int, limit: int = 20):
    recent = await client.get_messages(entity, limit=limit)
    candidates = [msg for msg in recent if msg.sender_id != me_id and (msg.message or msg.media)]
    if not candidates:
        return None
    return sorted(candidates, key=lambda item: item.id)[-1]


async def resolve_contact_chat(contact_query: str, strict: bool = False) -> str:
    """Resolve contact name/@username to a concrete chat ID."""
    chat_id, detail = await _resolve_contact(contact_query, strict=strict)
    if chat_id is None:
        return detail
    return f"{detail}\nUse this chat_id for cross-chat actions: {chat_id}"


async def send_message_to_contact(contact_query: str, message: str, strict: bool = False) -> str:
    """Resolve contact and send a message to the correct chat."""
    chat_id, detail = await _resolve_contact(contact_query, strict=strict)
    if chat_id is None:
        return detail

    send_result = await send_message(chat_id=chat_id, message=message)
    return f"{detail}\n{send_result}"


async def send_and_pin_to_contact(contact_query: str, message: str, strict: bool = False) -> str:
    """Resolve contact, send message, and pin that message in the same chat."""
    chat_id, detail = await _resolve_contact(contact_query, strict=strict)
    if chat_id is None:
        return detail

    client = messaging_api.client
    if client is None:
        return "Telegram client is not initialized."

    try:
        entity = await client.get_entity(chat_id)
        sent = await client.send_message(entity, message)
        pin_result = await pin_message(chat_id=chat_id, message_id=sent.id)
        return (
            f"{detail}\n"
            f"Message sent with id={sent.id}.\n"
            f"{pin_result}"
        )
    except Exception as e:
        return f"{detail}\nFailed to send and pin in chat {chat_id}: {e}"


async def run_chat_sequence(
    target_query: str,
    steps: List[dict],
    strict: bool = False,
    default_wait_seconds: int = 8,
    stop_on_error: bool = True,
) -> str:
    """
    Execute deterministic multi-step cross-chat flows in a resolved chat/bot.

    Supported actions:
    - resolve/switch_target/set_target: resolve another chat during sequence
    - send/send_message: send text to active target chat
    - wait_reply/wait: wait for incoming reply after last known message
    - capture/capture_latest/read_latest: capture latest incoming message now
    - press_button/click_button: click inline button (by text or index)
    - pin_last_sent/pin_sent: pin the last sent message
    - sleep/delay: wait for N seconds
    """
    if not isinstance(steps, list) or not steps:
        return "Invalid sequence: steps must be a non-empty list."
    if len(steps) > MAX_SEQUENCE_STEPS:
        return f"Invalid sequence: too many steps ({len(steps)}), max is {MAX_SEQUENCE_STEPS}."

    client = messaging_api.client
    if client is None:
        return "Telegram client is not initialized."

    active_chat_id, detail = await _resolve_contact(target_query, strict=strict)
    if active_chat_id is None:
        return detail

    try:
        me = await client.get_me()
        active_entity = await client.get_entity(active_chat_id)
    except Exception as e:
        return f"{detail}\nFailed to initialize target chat: {e}"

    me_id = me.id
    last_sent_id: Optional[int] = None
    last_captured_id: Optional[int] = None
    last_captured_text: Optional[str] = None
    transcript: List[str] = [detail]

    def fail(step_index: int, message: str) -> str:
        line = f"{step_index}. ERROR: {message}"
        transcript.append(line)
        transcript.append("Sequence stopped.")
        return "\n".join(transcript)

    for idx, raw_step in enumerate(steps, start=1):
        if not isinstance(raw_step, dict):
            if stop_on_error:
                return fail(idx, "Each step must be an object.")
            transcript.append(f"{idx}. skipped invalid step")
            continue

        action = str(raw_step.get("action", "")).strip().lower()
        if not action:
            if stop_on_error:
                return fail(idx, "Missing action.")
            transcript.append(f"{idx}. skipped missing action")
            continue

        try:
            if action in {"resolve", "switch_target", "set_target"}:
                query = (
                    raw_step.get("target_query")
                    or raw_step.get("query")
                    or raw_step.get("target")
                )
                if not query:
                    if stop_on_error:
                        return fail(idx, "resolve action requires target_query/query.")
                    transcript.append(f"{idx}. resolve skipped (missing query)")
                    continue
                step_strict = bool(raw_step.get("strict", strict))
                resolved_id, resolved_detail = await _resolve_contact(str(query), strict=step_strict)
                if resolved_id is None:
                    if stop_on_error:
                        return fail(idx, resolved_detail)
                    transcript.append(f"{idx}. resolve failed: {resolved_detail}")
                    continue
                active_chat_id = resolved_id
                active_entity = await client.get_entity(active_chat_id)
                transcript.append(f"{idx}. resolve: {resolved_detail}")
                continue

            if action in {"send", "send_message"}:
                text = raw_step.get("text") or raw_step.get("message")
                if not text:
                    if stop_on_error:
                        return fail(idx, "send action requires text/message.")
                    transcript.append(f"{idx}. send skipped (missing text)")
                    continue
                sent = await client.send_message(active_entity, str(text))
                last_sent_id = sent.id
                transcript.append(
                    f"{idx}. send: chat_id={active_chat_id} message_id={sent.id}"
                )
                continue

            if action in {"wait_reply", "wait"}:
                timeout_seconds = _to_int(
                    raw_step.get("timeout_seconds", default_wait_seconds),
                    default_wait_seconds,
                    2,
                    60,
                )
                after_message_id = raw_step.get("after_message_id")
                if after_message_id is None:
                    after_message_id = last_sent_id or last_captured_id or 0
                after_message_id = _to_int(after_message_id, 0, 0, 10**12)

                incoming = await _wait_for_incoming(
                    client=client,
                    entity=active_entity,
                    me_id=me_id,
                    min_id=after_message_id,
                    timeout_seconds=timeout_seconds,
                )
                if incoming is None:
                    if stop_on_error:
                        return fail(
                            idx,
                            f"No reply received in {timeout_seconds}s for chat_id={active_chat_id}.",
                        )
                    transcript.append(
                        f"{idx}. wait: no reply within {timeout_seconds}s (chat_id={active_chat_id})"
                    )
                    continue

                last_captured_id = incoming.id
                last_captured_text = incoming.message or "[media/no text]"
                transcript.append(
                    f"{idx}. wait_reply: captured message_id={incoming.id} "
                    f"chat_id={active_chat_id} text={_truncate(last_captured_text, 180)}"
                )
                continue

            if action in {"capture", "capture_latest", "read_latest"}:
                incoming = await _latest_incoming(
                    client=client,
                    entity=active_entity,
                    me_id=me_id,
                    limit=_to_int(raw_step.get("limit", 20), 20, 1, 50),
                )
                if incoming is None:
                    if stop_on_error:
                        return fail(idx, f"No incoming message found in chat_id={active_chat_id}.")
                    transcript.append(f"{idx}. capture: no incoming message found")
                    continue

                last_captured_id = incoming.id
                last_captured_text = incoming.message or "[media/no text]"
                transcript.append(
                    f"{idx}. capture: message_id={incoming.id} "
                    f"chat_id={active_chat_id} text={_truncate(last_captured_text, 180)}"
                )
                continue

            if action in {"press_button", "click_button"}:
                button_text = raw_step.get("button_text")
                button_index = raw_step.get("button_index")
                if button_index is not None:
                    button_index = _to_int(button_index, -1, -1, 100)
                    if button_index < 0:
                        button_index = None

                if not button_text and button_index is None:
                    if stop_on_error:
                        return fail(idx, "press_button requires button_text or button_index.")
                    transcript.append(f"{idx}. press_button skipped (missing selector)")
                    continue

                source = str(raw_step.get("message_source", "last_captured")).strip().lower()
                message_id = raw_step.get("message_id")
                if message_id is None and source == "last_captured":
                    message_id = last_captured_id
                if message_id is not None:
                    message_id = _to_int(message_id, 0, 0, 10**12)

                press_result = await press_inline_button(
                    chat_id=active_chat_id,
                    message_id=message_id,
                    button_text=str(button_text) if button_text else None,
                    button_index=button_index,
                )
                transcript.append(f"{idx}. press_button: {_truncate(press_result, 220)}")
                if stop_on_error and _is_error_text(press_result):
                    transcript.append("Sequence stopped.")
                    return "\n".join(transcript)

                auto_wait = bool(raw_step.get("wait_reply", False))
                if auto_wait:
                    timeout_seconds = _to_int(
                        raw_step.get("timeout_seconds", default_wait_seconds),
                        default_wait_seconds,
                        2,
                        60,
                    )
                    after_message_id = message_id or last_captured_id or last_sent_id or 0
                    incoming = await _wait_for_incoming(
                        client=client,
                        entity=active_entity,
                        me_id=me_id,
                        min_id=int(after_message_id),
                        timeout_seconds=timeout_seconds,
                    )
                    if incoming:
                        last_captured_id = incoming.id
                        last_captured_text = incoming.message or "[media/no text]"
                        transcript.append(
                            f"{idx}. wait_after_button: captured message_id={incoming.id} "
                            f"chat_id={active_chat_id} text={_truncate(last_captured_text, 180)}"
                        )
                continue

            if action in {"pin_last_sent", "pin_sent"}:
                if last_sent_id is None:
                    if stop_on_error:
                        return fail(idx, "No sent message is available to pin.")
                    transcript.append(f"{idx}. pin skipped (no last_sent)")
                    continue
                pin_result = await pin_message(chat_id=active_chat_id, message_id=last_sent_id)
                transcript.append(f"{idx}. pin_last_sent: {_truncate(pin_result, 180)}")
                if stop_on_error and _is_error_text(pin_result):
                    transcript.append("Sequence stopped.")
                    return "\n".join(transcript)
                continue

            if action in {"sleep", "delay"}:
                seconds = _to_int(raw_step.get("seconds", 1), 1, 0, 15)
                await asyncio.sleep(seconds)
                transcript.append(f"{idx}. sleep: {seconds}s")
                continue

            if stop_on_error:
                return fail(idx, f"Unknown action '{action}'.")
            transcript.append(f"{idx}. skipped unknown action '{action}'")
        except Exception as e:
            if stop_on_error:
                return fail(idx, f"{action} raised exception: {e}")
            transcript.append(f"{idx}. {action}: exception ({e})")

    transcript.append(
        f"Summary: completed={len(steps)} active_chat_id={active_chat_id} "
        f"last_message_id={last_captured_id or last_sent_id or 'none'}"
    )
    if last_captured_text is not None:
        transcript.append(
            "Latest captured reply:\n"
            + _truncate(last_captured_text, 1200)
        )
    return "\n".join(transcript)


TOOL_FUNCTIONS = {
    "resolve_contact_chat": resolve_contact_chat,
    "send_message_to_contact": send_message_to_contact,
    "send_and_pin_to_contact": send_and_pin_to_contact,
    "run_chat_sequence": run_chat_sequence,
}

__all__ = [
    "resolve_contact_chat",
    "send_message_to_contact",
    "send_and_pin_to_contact",
    "run_chat_sequence",
    "TOOL_FUNCTIONS",
]

