"""Shared command parsing and lightweight intent heuristics for main orchestration."""

import asyncio
import os
import re
import shlex
import shutil
from typing import List, Optional, Tuple

from core.router import AGENTS
from infrastructure.context.runtime import inspect_context

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)


def _extract_first_url(text: str) -> Optional[str]:
    if not text:
        return None
    match = URL_RE.search(text)
    if not match:
        return None
    return match.group(0).rstrip(").,]}>\"'")


def _parse_dl_request(args_text: str, replied_text: str) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Parse /dl arguments.

    Supports:
    - /dl <url>
    - /dl audio <url>
    - /dl -a <url>
    - /dl (while replying to message containing URL)
    """
    raw = (args_text or "").strip()
    audio_only = False

    lowered = raw.lower()
    if lowered.startswith("audio "):
        audio_only = True
        raw = raw[6:].strip()
    elif lowered.startswith("-a "):
        audio_only = True
        raw = raw[3:].strip()
    elif lowered.startswith("--audio "):
        audio_only = True
        raw = raw[8:].strip()

    url = _extract_first_url(raw)
    if not url:
        url = _extract_first_url(replied_text or "")

    if not url:
        return False, None, (
            "Error: Missing URL.\n"
            "Usage:\n"
            "`/dl <url>`\n"
            "`/dl audio <url>`"
        )

    return audio_only, url, None


def _download_with_ytdlp_sync(
    url: str,
    audio_only: bool,
    work_dir: str,
) -> Tuple[Optional[str], str, str]:
    """
    Blocking ytdlp download helper.
    Returns: (file_path, title, note)
    """
    try:
        import yt_dlp
    except ImportError:
        return None, "", "[error] Downloader is not available."

    ffmpeg_available = shutil.which("ffmpeg") is not None

    ydl_opts = {
        "outtmpl": os.path.join(work_dir, "%(title).80s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": False,
    }

    if audio_only:
        ydl_opts["format"] = "bestaudio/best"
        if ffmpeg_available:
            ydl_opts["postprocessors"] = [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ]
    else:
        # Use a single-file target to avoid mandatory ffmpeg merge paths.
        ydl_opts["format"] = "best[ext=mp4]/best"

    before = set(os.listdir(work_dir))

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info and "entries" in info and info["entries"]:
                info = info["entries"][0]
            title = (info or {}).get("title") or "download"
    except Exception:
        return None, "", "[error] Could not download this link."

    after = set(os.listdir(work_dir))
    candidates = [os.path.join(work_dir, name) for name in (after - before)]
    candidates = [path for path in candidates if os.path.isfile(path)]

    if not candidates:
        all_files = [
            os.path.join(work_dir, name)
            for name in os.listdir(work_dir)
            if os.path.isfile(os.path.join(work_dir, name))
        ]
        candidates = all_files

    if not candidates:
        return None, title, "[error] Could not prepare downloaded media."

    file_path = max(candidates, key=lambda path: os.path.getsize(path))

    note = ""
    if audio_only and not ffmpeg_available:
        note = "ffmpeg not found, sent original audio container without MP3 conversion."

    return file_path, title, note


async def _download_with_ytdlp(url: str, audio_only: bool, work_dir: str) -> Tuple[Optional[str], str, str]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: _download_with_ytdlp_sync(url=url, audio_only=audio_only, work_dir=work_dir),
    )


REFUSAL_MARKERS = (
    "i don't have access",
    "i do not have access",
    "i don't have the capability",
    "i do not have the capability",
    "i can't",
    "i cannot",
    "i am unable",
    "i'm unable",
    "cannot directly",
    "unable to",
)


def _looks_like_refusal(text: str) -> bool:
    lowered = (text or "").strip().lower()
    return any(marker in lowered for marker in REFUSAL_MARKERS)


TOOL_ERROR_MARKERS = (
    "[error]",
    "error in ",
    "function ",
    "failed",
    "not found",
    "invalid ",
    "missing ",
)

CHAT_LIST_HINTS = (
    "list my chats",
    "list chats",
    "chat list",
    "my chat list",
    "from my chat list",
    "show chats",
    "my chats",
)

OCR_HINTS = (
    "extract text",
    "extract the text",
    "ocr",
    "read text from",
    "text from image",
    "text from pdf",
    "extract text from",
)

CONTACT_LIST_HINTS = (
    "list contacts",
    "my contacts",
    "contacts list",
    "contact list",
    "all contacts",
    "show contacts",
)

TASK_CANCEL_HINTS = (
    "remove this task",
    "cancel this task",
    "delete this task",
    "stop this task",
    "remove task",
    "cancel task",
    "delete task",
    "cancel scheduled task",
)
TASK_ID_RE = re.compile(r"\bID:\s*([A-Za-z0-9_\-:.]+)")


def _looks_like_tool_error(text: str) -> bool:
    lowered = (text or "").strip().lower()
    return any(marker in lowered for marker in TOOL_ERROR_MARKERS)


def _is_chat_list_request(text: str) -> bool:
    msg = (text or "").lower()
    if any(phrase in msg for phrase in CHAT_LIST_HINTS):
        return True
    tokens = set(re.findall(r"[a-z0-9_@]+", msg))
    return ({"chat", "list"}.issubset(tokens)) or ({"chats", "list"}.issubset(tokens))


def _is_extract_text_request(text: str) -> bool:
    msg = (text or "").lower()
    return any(phrase in msg for phrase in OCR_HINTS)


def _is_contact_list_request(text: str) -> bool:
    msg = (text or "").lower()
    if any(phrase in msg for phrase in CONTACT_LIST_HINTS):
        return True
    tokens = set(re.findall(r"[a-z0-9_@]+", msg))
    return ({"list", "contacts"}.issubset(tokens)) or ({"my", "contacts"}.issubset(tokens))


def _is_cancel_task_request(text: str) -> bool:
    msg = (text or "").lower()
    if any(phrase in msg for phrase in TASK_CANCEL_HINTS):
        return True
    tokens = set(re.findall(r"[a-z0-9_@]+", msg))
    task_tokens = {"task", "tasks", "scheduled", "job", "jobs"}
    action_tokens = {"cancel", "remove", "delete", "stop"}
    return bool(tokens.intersection(task_tokens) and tokens.intersection(action_tokens))


def _extract_task_id_from_text(text: str) -> Optional[str]:
    ids = _extract_task_ids_from_text(text)
    return ids[0] if ids else None


def _extract_task_ids_from_text(text: str) -> List[str]:
    if not text:
        return []
    seen = set()
    ordered: List[str] = []
    for match in TASK_ID_RE.finditer(text):
        value = match.group(1).strip()
        if value and value not in seen:
            ordered.append(value)
            seen.add(value)
    return ordered


def _extract_recent_task_id(chat_id: int) -> Optional[str]:
    payload = inspect_context(chat_id)
    if not payload:
        return None

    candidates: List[str] = []
    last_response = payload.get("last_response")
    if last_response:
        candidates.append(str(last_response))

    for tool_item in reversed(payload.get("recent_tools", [])):
        tool_name = str(tool_item.get("tool", ""))
        if tool_name in {"list_scheduled_tasks", "get_dashboard"}:
            candidates.append(str(tool_item.get("result", "")))

    for text in candidates:
        task_id = _extract_task_id_from_text(text)
        if task_id:
            return task_id
    return None


def _parse_agent_override(user_text: str) -> Tuple[Optional[List[str]], str, Optional[str]]:
    """
    Parse optional override syntax:
    - agents=contacts,executor | your request
    - agents: contacts executor - your request
    """
    raw = (user_text or "").strip()
    match = re.match(
        r"^(?:agents?|route)\s*[:=]\s*([a-z0-9_,+\-\s]+)\s*(?:\|\s*|\-\s*)?(.*)$",
        raw,
        flags=re.IGNORECASE,
    )
    if not match:
        return None, raw, None

    requested = [tok.strip().lower() for tok in re.split(r"[,\+\s]+", match.group(1)) if tok.strip()]
    valid = []
    invalid = []
    for name in requested:
        if name in AGENTS and name not in valid:
            valid.append(name)
        elif name not in AGENTS:
            invalid.append(name)

    if not valid:
        known = ", ".join(sorted(AGENTS.keys()))
        return None, raw, f"No valid agent names found. Valid agents: {known}"

    cleaned = (match.group(2) or "").strip()
    if not cleaned:
        return None, raw, "Please include your request after agent override."

    if invalid:
        return valid[:3], cleaned, f"Ignored unknown agents: {', '.join(invalid)}"

    return valid[:3], cleaned, None


CONTACT_ROW_RE = re.compile(
    r"ID:\s*(-?\d+),\s*Name:\s*([^,\n]*)(?:,\s*Username:\s*@?([^,\n]+))?(?:,\s*Phone:\s*([^\n]+))?"
)

TARGET_ACTION_TOKENS = {
    "send",
    "message",
    "pin",
    "forward",
    "reply",
    "edit",
    "delete",
    "remove",
    "ban",
    "unban",
    "promote",
    "demote",
    "go",
}

CONTACT_DISAMBIGUATION_TOOLS = {
    "search_contacts",
    "resolve_contact_chat",
}


def _needs_target_disambiguation(text: str) -> bool:
    msg = (text or "").lower()
    if _is_chat_list_request(msg):
        return False
    tokens = set(re.findall(r"[a-z0-9_@]+", msg))
    return bool(tokens.intersection(TARGET_ACTION_TOKENS))


def _parse_contact_candidates(raw_text: str) -> List[dict]:
    rows = []
    for match in CONTACT_ROW_RE.finditer(raw_text or ""):
        rows.append(
            {
                "chat_id": int(match.group(1)),
                "name": (match.group(2) or "").strip() or "Unknown",
                "username": (match.group(3) or "").strip(),
                "phone": (match.group(4) or "").strip(),
            }
        )
    seen = set()
    deduped = []
    for row in rows:
        key = row["chat_id"]
        if key in seen:
            continue
        deduped.append(row)
        seen.add(key)
    return deduped


def _format_contact_choice_line(index: int, row: dict) -> str:
    username = f"@{row['username']}" if row.get("username") else "(no username)"
    return f"{index}. {row.get('name', 'Unknown')} | {username} | id={row['chat_id']}"


def _build_clarification_prompt(payload: dict) -> str:
    query = payload.get("query") or "target"
    choices = payload.get("choices") or []
    lines = [
        f"[clarify] Multiple matches found for '{query}'.",
        "Reply with one of:",
        "`/ai 1` (index), `/ai @username`, or `/ai <chat_id>`",
        "",
    ]
    for idx, row in enumerate(choices, start=1):
        lines.append(_format_contact_choice_line(idx, row))
    return "\n".join(lines)


def _resolve_contact_choice(raw_user_text: str, choices: List[dict]) -> Optional[dict]:
    raw = (raw_user_text or "").strip()
    if not raw or not choices:
        return None

    number_match = re.fullmatch(r"\d+", raw)
    if number_match:
        index = int(raw)
        if 1 <= index <= len(choices):
            return choices[index - 1]

    id_match = re.search(r"(?<!\w)(-?\d+)(?!\w)", raw)
    if id_match:
        chat_id = int(id_match.group(1))
        for row in choices:
            if int(row.get("chat_id")) == chat_id:
                return row

    username_match = re.search(r"@([A-Za-z0-9_]{3,})", raw)
    if username_match:
        wanted = username_match.group(1).lower()
        for row in choices:
            if (row.get("username") or "").lower() == wanted:
                return row

    raw_lower = raw.lower()
    name_hits = []
    for row in choices:
        name = (row.get("name") or "").lower()
        if name and raw_lower in name:
            name_hits.append(row)
    if len(name_hits) == 1:
        return name_hits[0]
    return None


def _safe_split(command_text: str) -> List[str]:
    try:
        return shlex.split(command_text)
    except Exception:
        return command_text.split()


def _normalize_clock_time(text: str) -> Optional[str]:
    msg = (text or "").lower()
    clock = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", msg)
    if clock:
        hour = int(clock.group(1))
        minute = int(clock.group(2))
        return f"{hour:02d}:{minute:02d}"

    ampm = re.search(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b", msg)
    if ampm:
        hour = int(ampm.group(1))
        minute = int(ampm.group(2) or "0")
        meridiem = ampm.group(3)
        if meridiem == "pm" and hour != 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        return f"{hour:02d}:{minute:02d}"

    return None


def _extract_channel_name(text: str) -> Optional[str]:
    raw = text or ""
    at_match = re.search(r"@([A-Za-z0-9_]{3,})", raw)
    if at_match:
        return at_match.group(1)

    lowered = raw.lower()
    keyword_match = re.search(
        r"(?:from|channel|add|activate|deactivate|pause|resume|remove)\s+([A-Za-z0-9_]{3,})\b",
        lowered,
    )
    if keyword_match:
        candidate = keyword_match.group(1)
        if candidate not in {"list", "all", "with", "about", "from", "channel"}:
            return candidate
    return None


def _extract_limit(text: str, default: int = 5, min_value: int = 1, max_value: int = 10) -> int:
    msg = (text or "").lower()

    word_to_num = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
    }

    # Strong explicit numeric forms.
    match = re.search(r"\b(\d{1,2})\s*(?:messages?|msgs?)\b", msg)
    if not match:
        match = re.search(r"\blimit\s*(\d{1,2})\b", msg)
    if match:
        value = int(match.group(1))
        return max(min_value, min(max_value, value))

    # Word-based forms: "one message", "two msgs", etc.
    word_match = re.search(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:messages?|msgs?)\b",
        msg,
    )
    if word_match:
        value = word_to_num[word_match.group(1)]
        return max(min_value, min(max_value, value))

    # "a message" / "single message" => 1
    if re.search(r"\b(?:a|single)\s+message\b", msg):
        return 1

    # Fallback for "bring/fetch 1 from ..."
    short_numeric = re.search(r"\b(?:bring|fetch|forward)\s+(\d{1,2})\b", msg)
    if short_numeric:
        value = int(short_numeric.group(1))
        return max(min_value, min(max_value, value))

    return default


def _extract_keyword_bundle(text: str) -> Optional[str]:
    raw = (text or "").strip()
    keyword_match = re.search(
        r"(?:about|regarding|with keyword|keyword\s*[:=]?)(?:\s+)(.+)$",
        raw,
        flags=re.IGNORECASE,
    )
    if not keyword_match:
        return None

    phrase = keyword_match.group(1).strip().strip(".")
    phrase = re.sub(r"\b(at|with)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b", "", phrase, flags=re.IGNORECASE)
    phrase = re.sub(r"^\s*(?:is|=|:)\s*", "", phrase, flags=re.IGNORECASE)
    parts = [p.strip() for p in re.split(r"\s*(?:\+|,|\band\b)\s*", phrase, flags=re.IGNORECASE) if p.strip()]
    if not parts:
        return None
    return "+".join(parts[:6])


def _canonicalize_fwd_command(command_text: str) -> Optional[str]:
    raw = (command_text or "").strip().strip("`")
    if not raw:
        return None
    if raw.startswith("/"):
        raw = raw[1:]
    parts = _safe_split(raw)
    if not parts:
        return None

    head = parts[0].lower().lstrip("!")
    mapping = {
        "addchannel": "addchannel",
        "listchannels": "listchannels",
        "deactivate": "deactivate",
        "activate": "activate",
        "removechannel": "removechannel",
        "bringfrom": "bringfrom",
    }
    canonical = mapping.get(head)
    if not canonical:
        return None
    return " ".join([f"!{canonical}", *parts[1:]])


def _parse_fwd_request_deterministic(user_request: str) -> Optional[str]:
    raw = (user_request or "").strip()
    if not raw:
        return None

    direct = _canonicalize_fwd_command(raw)
    if direct:
        return direct

    msg = raw.lower()
    if ("list" in msg and "channel" in msg) or msg in {"channels", "list"}:
        return "!listchannels"

    if any(word in msg for word in ("pause", "deactivate", "stop")):
        channel = _extract_channel_name(raw)
        if channel:
            return f"!deactivate {channel}"

    if any(word in msg for word in ("resume", "activate", "enable")):
        channel = _extract_channel_name(raw)
        if channel:
            return f"!activate {channel}"

    if any(word in msg for word in ("remove", "delete")):
        channel = _extract_channel_name(raw)
        if channel:
            return f"!removechannel {channel}"

    if any(word in msg for word in ("bring", "ring", "fetch", "forward now")):
        channel = _extract_channel_name(raw)
        if channel:
            limit = _extract_limit(raw, default=5)
            keyword = _extract_keyword_bundle(raw)
            cmd = f"!bringfrom {channel} {limit}"
            if keyword:
                cmd += f" {keyword}"
            return cmd

    if any(word in msg for word in ("add", "schedule", "every day")) and ("channel" in msg or " at " in msg):
        channel = _extract_channel_name(raw)
        fetch_time = _normalize_clock_time(raw)
        if channel and fetch_time:
            limit = _extract_limit(raw, default=5)
            keyword = _extract_keyword_bundle(raw)
            cmd = f"!addchannel {channel} {limit} {fetch_time}"
            if keyword:
                cmd += f" {keyword}"
            return cmd

    return None


def _sanitize_fwd_llm_output(raw_output: Optional[str]) -> str:
    """Normalize LLM fallback output to a single canonical command line."""
    if not raw_output:
        return ""

    text = raw_output.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    lines = [line.strip().strip("`") for line in text.splitlines() if line.strip()]
    if not lines:
        return ""

    first = re.sub(r"^[\-\*\d\.\)\s]+", "", lines[0]).strip()
    if first.upper().startswith("INVALID"):
        return "INVALID"
    return first


def _canonicalize_ud_command(command_text: str) -> Optional[str]:
    raw = (command_text or "").strip().strip("`")
    if not raw:
        return None
    if raw.startswith("/"):
        raw = raw[1:]
    match = re.match(r"^!?([A-Za-z][A-Za-z0-9_]*)\b(.*)$", raw)
    if not match:
        return None

    head = match.group(1).lower()
    tail = match.group(2) or ""
    mapping = {
        "listfolders": "listfolders",
        "listfiles": "listfiles",
        "upload": "upload",
        "download": "download",
        "delete": "delete",
        "deletefolder": "deletefolder",
        "removefolder": "deletefolder",
    }
    canonical = mapping.get(head)
    if not canonical:
        return None
    return f"!{canonical}{tail}"


def _extract_after_keyword(original: str, keyword: str) -> str:
    pattern = re.compile(rf"\b{re.escape(keyword)}\b\s+(.+)$", re.IGNORECASE)
    match = pattern.search(original or "")
    return match.group(1).strip() if match else ""


def _strip_wrapping_quotes(text: str) -> str:
    value = (text or "").strip()
    if len(value) >= 2 and ((value[0] == value[-1] == '"') or (value[0] == value[-1] == "'")):
        return value[1:-1].strip()
    return value


def _parse_ud_filename_and_folder(rest: str) -> Tuple[Optional[str], Optional[str]]:
    """Parse '<filename> [from <folder>]' while supporting quoted filenames with spaces."""
    value = (rest or "").strip()
    if not value:
        return None, None

    if re.search(r"\s+from\s+", value, flags=re.IGNORECASE):
        filename, folder = re.split(r"\s+from\s+", value, maxsplit=1, flags=re.IGNORECASE)
        filename = _strip_wrapping_quotes(filename)
        folder = _strip_wrapping_quotes(folder)
        return (filename or None), (folder or None)

    if value[0] in {"'", '"'}:
        quote = value[0]
        end = value.find(quote, 1)
        if end > 0:
            filename = value[1:end].strip()
            remainder = value[end + 1 :].strip()
            folder = _strip_wrapping_quotes(remainder) if remainder else None
            return (filename or None), (folder or None)

    # Legacy fallback: "<filename> <folder>" where filename looks file-like.
    parts = value.rsplit(maxsplit=1)
    if len(parts) == 2:
        left, right = parts
        if "." in left:
            return _strip_wrapping_quotes(left), _strip_wrapping_quotes(right)

    return _strip_wrapping_quotes(value), None


def _parse_ud_request_deterministic(user_request: str) -> Optional[str]:
    raw = (user_request or "").strip()
    if not raw:
        return None

    direct = _canonicalize_ud_command(raw)
    if direct:
        return direct

    msg = raw.lower()
    if "list" in msg and "folder" in msg:
        return "!listfolders"

    if "list" in msg and "file" in msg:
        folder_match = re.search(r"\bin\s+(.+)$", raw, flags=re.IGNORECASE)
        if folder_match:
            folder = _strip_wrapping_quotes(folder_match.group(1))
            return f"!listfiles {folder}"
        return "!listfiles"

    if "upload" in msg:
        payload = _extract_after_keyword(raw, "upload")
        if payload:
            lowered_payload = payload.lower()
            if lowered_payload.startswith("to "):
                folder = _strip_wrapping_quotes(payload[3:])
                if folder:
                    return f"!upload {folder}"
            elif lowered_payload not in {"this", "it", "file", "the file"}:
                folder = _strip_wrapping_quotes(payload)
                if folder:
                    return f"!upload {folder}"
        folder_match = re.search(r"\bto\s+(.+)$", raw, flags=re.IGNORECASE)
        if folder_match:
            folder = _strip_wrapping_quotes(folder_match.group(1))
            return f"!upload {folder}"
        return "!upload"

    if "download" in msg:
        payload = _extract_after_keyword(raw, "download")
        if payload:
            if re.search(r"\s+from\s+", payload, flags=re.IGNORECASE):
                filename, folder = re.split(r"\s+from\s+", payload, maxsplit=1, flags=re.IGNORECASE)
                return f"!download {_strip_wrapping_quotes(filename)} from {_strip_wrapping_quotes(folder)}"
            return f"!download {_strip_wrapping_quotes(payload)}"

    folder_delete = re.search(
        r"(?:delete|remove)\s+(?:the\s+)?(.+?)\s+folder\b",
        raw,
        flags=re.IGNORECASE,
    )
    if not folder_delete:
        folder_delete = re.search(
            r"(?:delete|remove)\s+folder\s+(.+)$",
            raw,
            flags=re.IGNORECASE,
        )
    if folder_delete:
        return f"!deletefolder {_strip_wrapping_quotes(folder_delete.group(1))}"

    if "delete" in msg or "remove" in msg:
        payload = _extract_after_keyword(raw, "delete") or _extract_after_keyword(raw, "remove")
        if payload:
            if re.search(r"\s+from\s+", payload, flags=re.IGNORECASE):
                filename, folder = re.split(r"\s+from\s+", payload, maxsplit=1, flags=re.IGNORECASE)
                return f"!delete {_strip_wrapping_quotes(filename)} from {_strip_wrapping_quotes(folder)}"
            return f"!delete {_strip_wrapping_quotes(payload)}"

    return None


def _sanitize_ud_llm_output(raw_output: Optional[str]) -> str:
    """Normalize UD fallback output to a single canonical command line."""
    if not raw_output:
        return ""

    text = raw_output.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    lines = [line.strip().strip("`") for line in text.splitlines() if line.strip()]
    if not lines:
        return ""

    first = re.sub(r"^[\-\*\d\.\)\s]+", "", lines[0]).strip()
    if first.upper().startswith("INVALID"):
        return "INVALID"
    return first

