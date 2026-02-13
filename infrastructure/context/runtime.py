"""Short-lived per-chat working context for multi-step task continuity."""

from collections import deque
from datetime import datetime, timedelta, timezone
import re
from typing import Any, Deque, Dict, Iterable, Optional, Sequence
from infrastructure.text.encoding import repair_mojibake_text as _repair_mojibake_text

CONTEXT_TTL_MINUTES = 30
MAX_HISTORY_ITEMS = 8
MAX_TEXT_CHARS = 320
DIAG_SPLIT_RE = re.compile(r"\n\s*\[diag\].*$", re.IGNORECASE | re.DOTALL)

TARGET_CHAT_ARG_KEYS = (
    "chat_id",
    "to_chat_id",
    "target_chat_id",
    "destination_chat_id",
    "dialog_id",
    "entity",
    "peer",
    "username",
)

MESSAGE_ARG_KEYS = (
    "message_id",
    "message_ids",
    "msg_id",
    "reply_to",
    "reply_to_id",
    "reply_to_message_id",
)

CHAT_ID_RESULT_PATTERNS = (
    re.compile(r"(?:chat[_\s-]*id|chat)\s*[:=#]?\s*(-?\d+)", re.IGNORECASE),
    re.compile(r"\bto\s+chat\s*(-?\d+)\b", re.IGNORECASE),
)

MESSAGE_ID_RESULT_PATTERNS = (
    re.compile(r"(?:message[_\s-]*id|msg[_\s-]*id)\s*[:=#]?\s*(-?\d+)", re.IGNORECASE),
    re.compile(r"\bmessage\s+(-?\d+)\b", re.IGNORECASE),
)

_STORE: Dict[int, Dict[str, Any]] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _truncate(value: Any, limit: int = MAX_TEXT_CHARS) -> str:
    text = "" if value is None else str(value)
    text = DIAG_SPLIT_RE.sub("", text).strip()
    text = _repair_mojibake_text(text)
    if len(text) > limit:
        return text[: max(0, limit - 1)].rstrip() + "…"
    return text


def _to_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if re.fullmatch(r"-?\d+", stripped):
            try:
                return int(stripped)
            except ValueError:
                return None
    if isinstance(value, (list, tuple)):
        for item in reversed(value):
            parsed = _to_int(item)
            if parsed is not None:
                return parsed
    return None


def _normalize_target_ref(value: Any) -> Optional[Any]:
    parsed_int = _to_int(value)
    if parsed_int is not None:
        return parsed_int
    if isinstance(value, str):
        stripped = value.strip()
        if stripped and len(stripped) <= 128 and " " not in stripped:
            return stripped
    if isinstance(value, (list, tuple)):
        for item in reversed(value):
            parsed = _normalize_target_ref(item)
            if parsed is not None:
                return parsed
    return None


def _extract_first_int_from_args(args: Dict[str, Any], keys: Iterable[str]) -> Optional[int]:
    for key in keys:
        if key not in args:
            continue
        parsed = _to_int(args.get(key))
        if parsed is not None:
            return parsed
    return None


def _extract_first_target_from_args(args: Dict[str, Any], keys: Iterable[str]) -> Optional[Any]:
    for key in keys:
        if key not in args:
            continue
        parsed = _normalize_target_ref(args.get(key))
        if parsed is not None:
            return parsed
    return None


def _extract_first_int_from_text(text: str, patterns: Sequence[re.Pattern]) -> Optional[int]:
    for pattern in patterns:
        match = pattern.search(text)
        if not match:
            continue
        try:
            return int(match.group(1))
        except ValueError:
            continue
    return None


def _prune_expired() -> None:
    cutoff = _now() - timedelta(minutes=CONTEXT_TTL_MINUTES)
    stale_keys = [
        chat_id
        for chat_id, payload in _STORE.items()
        if payload.get("updated_at", _now()) < cutoff
    ]
    for chat_id in stale_keys:
        _STORE.pop(chat_id, None)


def _ensure(chat_id: int) -> Dict[str, Any]:
    _prune_expired()
    if chat_id not in _STORE:
        _STORE[chat_id] = {
            "updated_at": _now(),
            "last_user_command": "",
            "last_response": "",
            "last_target_chat_id": None,
            "last_message_id": None,
            "last_command_message_id": None,
            "recent_tools": deque(maxlen=MAX_HISTORY_ITEMS),
            "pending_clarification": None,
        }
    return _STORE[chat_id]


def update_from_event(
    chat_id: int,
    command_message_id: Optional[int] = None,
    replied_message_id: Optional[int] = None,
) -> None:
    """Seed context from the current /ai command event before tool execution."""
    payload = _ensure(chat_id)
    payload["updated_at"] = _now()

    if payload.get("last_target_chat_id") is None:
        payload["last_target_chat_id"] = chat_id

    cmd_id = _to_int(command_message_id)
    if cmd_id is not None:
        payload["last_command_message_id"] = cmd_id
        if payload.get("last_message_id") is None:
            payload["last_message_id"] = cmd_id

    reply_id = _to_int(replied_message_id)
    if reply_id is not None:
        payload["last_message_id"] = reply_id


def update_from_tool_call(chat_id: int, tool_name: str, args: Dict[str, Any], result: Any) -> None:
    """Record tool call details for short-term continuity."""
    payload = _ensure(chat_id)
    payload["updated_at"] = _now()
    args = args or {}
    result_text = str(result)

    # Track likely target/message identifiers for references like "that chat" / "that message".
    target_chat_ref = _extract_first_target_from_args(args, TARGET_CHAT_ARG_KEYS)
    if target_chat_ref is None:
        target_chat_ref = _extract_first_int_from_text(result_text, CHAT_ID_RESULT_PATTERNS)
    if target_chat_ref is not None:
        payload["last_target_chat_id"] = target_chat_ref
    elif payload.get("last_target_chat_id") is None:
        payload["last_target_chat_id"] = chat_id

    message_id = _extract_first_int_from_args(args, MESSAGE_ARG_KEYS)
    if message_id is None:
        message_id = _extract_first_int_from_text(result_text, MESSAGE_ID_RESULT_PATTERNS)
    if message_id is not None:
        payload["last_message_id"] = message_id

    payload["recent_tools"].append(
        {
            "time": _now().isoformat(),
            "tool": tool_name,
            "args": _truncate(args),
            "result": _truncate(result_text),
        }
    )


def update_from_turn(chat_id: int, user_command: str, response_text: str) -> None:
    """Record last command/response for context injection."""
    payload = _ensure(chat_id)
    payload["updated_at"] = _now()
    payload["last_user_command"] = _truncate(user_command)
    payload["last_response"] = _truncate(response_text)
    if payload.get("last_target_chat_id") is None:
        payload["last_target_chat_id"] = chat_id


def get_context_summary(chat_id: int) -> str:
    """Return concise context for prompt injection."""
    payload = _STORE.get(chat_id)
    if not payload:
        return ""

    _prune_expired()
    payload = _STORE.get(chat_id)
    if not payload:
        return ""

    tools: Deque[Dict[str, Any]] = payload.get("recent_tools", deque())
    recent = list(tools)[-3:]
    tool_lines = [
        f"- {item['tool']} | args={item['args']} | result={item['result']}"
        for item in recent
    ]
    tools_text = "\n".join(tool_lines) if tool_lines else "- none"

    return (
        "Working context (TTL 30m):\n"
        f"last_target_chat_id: {payload.get('last_target_chat_id')}\n"
        f"last_message_id: {payload.get('last_message_id')}\n"
        f"last_command_message_id: {payload.get('last_command_message_id')}\n"
        f"last_user_command: {payload.get('last_user_command')}\n"
        f"last_response: {payload.get('last_response')}\n"
        f"pending_clarification: {'yes' if payload.get('pending_clarification') else 'no'}\n"
        f"recent_tools:\n{tools_text}"
    )


def inspect_context(chat_id: int) -> Optional[Dict[str, Any]]:
    """Return raw context for diagnostics commands."""
    _prune_expired()
    payload = _STORE.get(chat_id)
    if not payload:
        return None
    return {
        "updated_at": payload.get("updated_at").isoformat(),
        "last_user_command": _repair_mojibake_text(payload.get("last_user_command") or ""),
        "last_response": _repair_mojibake_text(payload.get("last_response") or ""),
        "last_target_chat_id": payload.get("last_target_chat_id"),
        "last_message_id": payload.get("last_message_id"),
        "last_command_message_id": payload.get("last_command_message_id"),
        "pending_clarification": payload.get("pending_clarification"),
        "recent_tools": [
            {
                **item,
                "args": _repair_mojibake_text(str(item.get("args", ""))),
                "result": _repair_mojibake_text(str(item.get("result", ""))),
            }
            for item in list(payload.get("recent_tools", []))
        ],
    }


def clear_context(chat_id: int) -> bool:
    """Clear context for a specific chat."""
    return _STORE.pop(chat_id, None) is not None


def set_pending_clarification(chat_id: int, payload: Dict[str, Any]) -> None:
    """Persist a short-lived clarification request for next /ai turn."""
    item = _ensure(chat_id)
    item["updated_at"] = _now()
    item["pending_clarification"] = {
        "created_at": _now().isoformat(),
        **payload,
    }


def get_pending_clarification(chat_id: int) -> Optional[Dict[str, Any]]:
    """Read pending clarification payload, if any."""
    _prune_expired()
    item = _STORE.get(chat_id)
    if not item:
        return None
    pending = item.get("pending_clarification")
    return pending if pending else None


def clear_pending_clarification(chat_id: int) -> bool:
    """Clear pending clarification for a specific chat."""
    item = _STORE.get(chat_id)
    if not item:
        return False
    had_value = bool(item.get("pending_clarification"))
    item["pending_clarification"] = None
    item["updated_at"] = _now()
    return had_value
