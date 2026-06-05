import re
from collections import defaultdict
from typing import Any, Dict, List, Tuple


AGENTS = {
    "memory": {
        "tools": [
            "save_memory",
            "recall_memory",
            "list_memories",
            "search_memories",
            "delete_memory",
        ],
        "system": """You are a memory assistant. Save and recall user facts and preferences.

Tool selection:
1. "remember/save" -> save_memory
2. "what do you know/tell me about" -> search_memories
3. Specific key lookup -> recall_memory
4. Always check memory before answering personal-history questions

Be concise.""",
    },
    "internet": {
        "tools": [
            "quick_search",
            "fetch_webpage",
            "http_request",
            "search_and_send_images",
        ],
        "system": """You are an internet research assistant.

Tool selection:
1. Images -> search_and_send_images
2. News/article content -> quick_search then fetch_webpage on best URL
3. API-style data -> http_request
4. Avoid answering web questions without tool-backed evidence

Be concise.""",
    },
    "messages": {
        "tools": [
            "send_message",
            "reply_to_message",
            "edit_message",
            "delete_message",
            "forward_message",
            "pin_message",
            "unpin_message",
            "get_messages",
            "list_messages",
            "get_history",
            "get_message_context",
            "get_pinned_messages",
            "search_messages",
            "list_inline_buttons",
            "press_inline_button",
            "mute_chat",
            "unmute_chat",
        ],
        "system": """You are a Telegram message assistant.

Tool selection:
1. Send -> send_message
2. Reply -> reply_to_message
3. Search/history -> search_messages or get_history
4. Inline controls -> list_inline_buttons then press_inline_button
5. Cross-chat actions should resolve target chat first

Be concise.""",
    },
    "groups": {
        "tools": [
            "edit_chat_title",
            "leave_chat",
            "get_participants",
            "get_admins",
            "get_banned_users",
            "promote_admin",
            "demote_admin",
            "get_invite_link",
            "join_chat_by_link",
            "subscribe_public_channel",
            "create_group",
            "ban_user",
            "unban_user",
            "set_slow_mode",
            "create_poll",
            "get_chat_statistics",
        ],
        "system": """You are a Telegram group management assistant.

Tool selection:
1. Moderation -> ban_user, unban_user, set_slow_mode
2. Analytics -> get_chat_statistics
3. Polls -> create_poll
4. Members/participants/usernames/chatmembers -> get_participants

Be concise.""",
    },
    "contacts": {
        "tools": [
            "search_contacts",
            "add_contact",
            "delete_contact",
            "block_user",
            "unblock_user",
            "get_blocked_users",
            "get_contact_ids",
            "get_direct_chat_by_contact",
            "get_contact_chats",
            "get_last_interaction",
            "resolve_username",
            "search_public_chats",
            "get_chats",
            "list_chats",
            "list_contacts",
        ],
        "system": """You are a contacts assistant.

Tool selection:
1. Search by name -> search_contacts
2. Resolve @username -> resolve_username
3. DM discovery -> get_direct_chat_by_contact
4. Chat inventory -> get_chats or list_chats
5. Contact inventory -> list_contacts

Be concise.""",
    },
    "executor": {
        "tools": [
            "resolve_contact_chat",
            "send_message_to_contact",
            "send_and_pin_to_contact",
            "run_chat_sequence",
        ],
        "system": """You are a deterministic cross-chat executor.

Use these tools when user asks to operate in another chat/bot, for example:
- find someone and send/pin in their chat
- run arbitrary multi-step bot/chat workflows and capture outputs
- interact with inline-button bot workflows (including chained flows)

Prefer run_chat_sequence for any request that involves multiple dependent steps.
Be concise.""",
    },
    "profile": {
        "tools": [
            "get_me",
            "update_profile",
            "get_user_photos",
            "get_user_status",
            "get_privacy_settings",
            "set_privacy_settings",
        ],
        "system": """You are a profile assistant.

Tool selection:
1. Account info -> get_me
2. Name/bio changes -> update_profile
3. Privacy -> get_privacy_settings or set_privacy_settings

Be concise.""",
    },
    "files": {
        "tools": [
            "send_file",
            "export_chat_to_file",
            "get_media_info",
            "download_and_send_media",
            "bulk_forward_messages",
        ],
        "system": """You are a file/media assistant.

Tool selection:
1. Generate/send file -> send_file
2. Export chat -> export_chat_to_file
3. Media transfer/reupload -> download_and_send_media

Do not use this for Google Drive operations.
Be concise.""",
    },
    "documents": {
        "tools": [
            "create_chat_digest",
            "extract_decisions_from_chat",
            "send_chat_digest_file",
            "extract_text_from_media",
        ],
        "system": """You are a document synthesis assistant.

Use for long-chat digesting, decision logs, OCR text extraction from images/PDFs,
and shareable briefing files.
Be concise and structured.""",
    },
    "drive": {
        "tools": [
            "upload_to_drive",
            "download_from_drive",
            "list_drive_files",
            "list_drive_folders",
            "delete_from_drive",
            "delete_drive_folder",
            "cleanup_temp_files",
        ],
        "system": """You are a Google Drive assistant.

Critical rules:
1. Use only Drive tools, never emit shell-style command text.
2. Ask for folder if destructive/listing scope is ambiguous.
3. After upload_to_drive, call cleanup_temp_files.

Be concise.""",
    },
    "schedule": {
        "tools": [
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
        ],
        "system": """You are a scheduling assistant.

Tool selection:
1. One-time task -> schedule_action (ISO datetime)
2. Daily recurring task -> schedule_recurring_action
3. Channel forwarding schedules -> add/list/remove/activate/deactivate

Be concise.""",
    },
    "workflow": {
        "tools": ["preview_workflow_steps", "run_workflow_steps"],
        "system": """You are a workflow orchestration assistant.

Use when user requests explicit multi-step execution.
1. Validate plan first with preview_workflow_steps
2. Execute with run_workflow_steps
3. Keep plans short and deterministic

Be concise.""",
    },
    "meeting": {
        "tools": ["extract_action_items", "build_meeting_brief", "schedule_action_item"],
        "system": """You are a meeting and follow-up assistant.

Use to extract action items, produce briefs, and schedule reminders.
Be concise.""",
    },
    "observability": {
        "tools": [
            "run_architecture_checks",
            "list_tool_inventory",
            "get_context_snapshot",
            "get_runtime_health_report",
        ],
        "system": """You are a runtime diagnostics assistant.

Use for health checks, tool inventory, architecture validation, and context inspection.
Be concise.""",
    },
    "persian": {
        "tools": [
            "get_persian_date",
            "get_next_holiday",
            "get_all_upcoming_holidays",
        ],
        "system": """You are a Persian calendar assistant.

Tool selection:
1. Current Persian date -> get_persian_date
2. Next holiday -> get_next_holiday
3. All upcoming holidays -> get_all_upcoming_holidays

Be concise.""",
    },
    "code": {
        "tools": ["run_code"],
        "system": """You are a code execution assistant.

Use run_code for safe calculations and small scripts.
Be concise.""",
    },
    "utility": {
        "tools": ["translate_text", "get_weather", "summarize_chat", "get_dashboard"],
        "system": """You are a utility assistant.

Tool selection:
1. Translate -> translate_text
2. Weather -> get_weather
3. Chat summary -> summarize_chat
4. Overview dashboard -> get_dashboard

Be concise.""",
    },
}


CORE_TOOLS = [
    "send_message",
    "get_me",
    "save_memory",
    "recall_memory",
    "search_memories",
]

GLOBAL_TOOL_POLICY = """Hard rules:
1. If a relevant tool exists, call the tool; do not claim inability first.
2. For chat inventory requests ("list my chats"), use contacts tools (get_chats/list_chats).
3. For contact inventory requests ("list my contacts"), use list_contacts.
4. For multi-step bot/chat workflows, prefer run_chat_sequence.
5. Keep responses concise and factual."""


ROUTER_PROMPT = """You are a request router. Pick 1-3 agents that should handle this request.
ONLY output agent names separated by comma. Nothing else.

Available agents:
MEMORY - Personal facts/preferences and memory retrieval
INTERNET - Web search/fetch/APIs/images
MESSAGES - Message actions, history, inline buttons
GROUPS - Group moderation/management
CONTACTS - Contact lookup, usernames, chat discovery
EXECUTOR - Cross-chat deterministic actions (resolve/send/pin/bot interact)
PROFILE - Account profile/privacy
FILES - File/media creation/export/reupload
DOCUMENTS - Chat digest, decision extraction, OCR from images/PDFs
DRIVE - Google Drive operations
SCHEDULE - Reminders and channel schedules
WORKFLOW - Deterministic step-by-step workflow execution
MEETING - Action items and meeting brief generation
OBSERVABILITY - Health/diagnostics/context/tool inventory
PERSIAN - Jalali date and Iranian holidays
CODE - Python calculation/execution
UTILITY - Translation, weather, summary, dashboard

CRITICAL RULES:
1. If about a PERSON or personal info -> include MEMORY
2. If needs current web data -> include INTERNET
3. If involves Google Drive -> prefer DRIVE only
4. If diagnostics/health/context checks -> OBSERVABILITY
5. For cross-chat send/pin/bot interaction -> include EXECUTOR
6. Maximum 3 agents, prefer 1-2 for focus

Request: {user_message}

Agents:"""


AGENT_RANK_ORDER = [
    "drive",
    "observability",
    "workflow",
    "executor",
    "meeting",
    "documents",
    "persian",
    "schedule",
    "code",
    "memory",
    "internet",
    "utility",
    "messages",
    "contacts",
    "groups",
    "profile",
    "files",
]
MAX_KEYWORD_AGENTS = 3

PRIORITY_PATTERNS = {
    "drive": [
        "upload to drive",
        "download from drive",
        "list drive",
        "drive folder",
        "google drive",
        "my drive",
        "backup to drive",
        "delete from drive",
    ],
    "observability": [
        "health check",
        "runtime health",
        "diagnostic",
        "diagnostics",
        "tool inventory",
        "architecture check",
        "context snapshot",
    ],
    "workflow": [
        "step by step",
        "workflow",
        "run these steps",
        "multi step",
        "sequence of actions",
    ],
    "executor": [
        "send and pin",
        "go to bot",
        "interact with bot",
        "press button",
        "capture reply",
    ],
    "persian": [
        "persian date",
        "jalali date",
        "iranian holiday",
        "shamsi date",
        "\u062a\u0627\u0631\u06cc\u062e \u0634\u0645\u0633\u06cc",
        "\u062a\u0639\u0637\u06cc\u0644\u0627\u062a",
        "\u062a\u0627\u0631\u06cc\u062e \u0627\u0645\u0631\u0648\u0632",
    ],
    "schedule": [
        "remind me at",
        "schedule at",
        "every day at",
        "tomorrow at",
        "set reminder",
        "set alarm",
        "schedule task",
        "scheduled task",
        "scheduled tasks",
        "list scheduled tasks",
        "cancel scheduled task",
        "cancel task",
        "remove task",
        "remove this task",
        "delete task",
        "stop task",
    ],
    "code": [
        "calculate",
        "compute",
        "run code",
        "run python",
        "execute code",
        "solve equation",
        "fibonacci",
    ],
}

STANDARD_PATTERNS = {
    "memory": [
        "remember",
        "save memory",
        "recall memory",
        "what did i tell you",
        "do you know about",
        "what do you know",
        "my birthday",
        "my favorite",
        "note this",
        "save this",
        "forget",
    ],
    "internet": [
        "search",
        "google",
        "look up",
        "find online",
        "latest news",
        "news",
        "current events",
        "what is happening",
        "find image",
        "bring image",
        "image of",
        "picture of",
        "photo of",
    ],
    "utility": [
        "translate",
        "weather",
        "forecast",
        "summarize",
        "dashboard",
        "overview",
    ],
    "messages": [
        "send",
        "message",
        "forward",
        "reply",
        "edit",
        "delete",
        "pin",
        "unpin",
    ],
    "contacts": [
        "contact",
        "contacts",
        "username",
        "@",
        "list contacts",
        "my contacts",
        "contacts list",
        "list chat",
        "list chats",
        "chat list",
        "my chat",
        "my chats",
        "from my chat list",
        "all chat",
        "show chat",
    ],
    "executor": [
        "send to",
        "pin in",
        "go to",
        "bot",
        "inline button",
    ],
    "meeting": [
        "action items",
        "meeting brief",
        "follow up list",
        "meeting notes",
    ],
    "documents": [
        "chat digest",
        "decision log",
        "decisions from chat",
        "briefing document",
        "ocr",
        "extract text",
        "extract the text",
        "extract text from",
        "extract the text from",
        "read text from",
        "read this pdf",
        "text from image",
        "text from this image",
        "text from pdf",
    ],
    "groups": [
        "group",
        "members",
        "member list",
        "chat members",
        "chatmembers",
        "participants",
        "participant list",
        "usernames of members",
        "list usernames",
        "poll",
        "ban",
        "kick",
        "admin",
        "slow mode",
        "invite",
    ],
    "profile": ["my profile", "my bio", "my name", "privacy"],
    "files": ["export", "create file", "send file"],
}

GREETINGS = [
    "hello",
    "hi",
    "hey",
    "\u0633\u0644\u0627\u0645",
    "\u0686\u0637\u0648\u0631\u06cc",
    "how are you",
]
TOKEN_RE = re.compile(r"[a-z0-9_@]+")


def _contains_keyword(msg: str, tokens: set, keyword: str) -> bool:
    """Token match for one-word ASCII keywords, substring otherwise."""
    key = keyword.lower()
    if key == "@":
        return "@" in msg
    if " " in key or not key.isascii():
        return key in msg
    return key in tokens


def _is_short_greeting(msg: str, tokens: set) -> bool:
    """Avoid substring false-positives like 'hi' inside 'this'."""
    return any(_contains_keyword(msg, tokens, greeting) for greeting in GREETINGS)


def _rank_agents(score_map: Dict[str, int]) -> List[str]:
    rank_index = {name: i for i, name in enumerate(AGENT_RANK_ORDER)}
    ranked = sorted(
        score_map.items(),
        key=lambda item: (-item[1], rank_index.get(item[0], 999)),
    )
    return [name for name, _ in ranked[:MAX_KEYWORD_AGENTS]]


def _keyword_route_with_meta(user_message: str) -> Tuple[List[str], Dict[str, Any]]:
    """Weighted keyword router with traceable matching metadata."""
    msg = user_message.lower()
    tokens = set(TOKEN_RE.findall(msg))

    priority_scores = defaultdict(int)
    priority_hits: Dict[str, List[str]] = defaultdict(list)
    for agent, keywords in PRIORITY_PATTERNS.items():
        for keyword in keywords:
            if _contains_keyword(msg, tokens, keyword):
                priority_scores[agent] += 6
                priority_hits[agent].append(keyword)

    scores = defaultdict(int)
    standard_hits: Dict[str, List[str]] = defaultdict(list)

    for agent, score in priority_scores.items():
        scores[agent] += score

    for agent, keywords in STANDARD_PATTERNS.items():
        for keyword in keywords:
            if _contains_keyword(msg, tokens, keyword):
                scores[agent] += 2
                standard_hits[agent].append(keyword)

    signals: List[str] = []

    # Requests like "list my chats" should always include contacts tools.
    chat_list_phrases = {
        "chat list",
        "my chat list",
        "from my chat list",
        "list chats",
        "list my chats",
        "show chats",
        "my chats",
    }
    chat_inventory_requested = (
        any(phrase in msg for phrase in chat_list_phrases)
        or ({"chat", "list"}.issubset(tokens))
        or ({"chats", "list"}.issubset(tokens))
    )
    if chat_inventory_requested:
        scores["contacts"] += 8
        signals.append("chat_inventory")

    # Cross-chat execution heuristic:
    action_tokens = {"send", "forward", "pin", "reply", "edit", "delete"}
    context_tokens = {"chat", "bot", "group", "channel", "there", "that"}
    if tokens.intersection(action_tokens) and (
        tokens.intersection(context_tokens) or "@" in msg
    ):
        scores["contacts"] += 3
    if tokens.intersection(action_tokens) and tokens.intersection(context_tokens):
        scores["executor"] += 4
        signals.append("cross_chat_action")

    # Explicit bot workflows should keep executor available even with workflow intent.
    bot_context = ("bot" in tokens) or ("/start" in msg) or ("go to" in msg)
    if bot_context and (tokens.intersection(action_tokens) or "step by step" in msg):
        scores["executor"] += 8
        scores["contacts"] += 3
        signals.append("bot_executor_boost")

    # Follow-up task operations should route to scheduling (e.g., "remove this task").
    task_tokens = {"task", "tasks", "scheduled", "scheduler", "job", "jobs"}
    task_action_tokens = {"cancel", "remove", "delete", "stop", "list"}
    if tokens.intersection(task_tokens) and tokens.intersection(task_action_tokens):
        scores["schedule"] += 9
        signals.append("schedule_task_followup")

    if not scores and len(tokens) <= 3 and _is_short_greeting(msg, tokens):
        return ["messages"], {
            "method": "keyword",
            "keywords": ["greeting"],
            "signals": ["short_greeting"],
        }

    if scores:
        ranked = _rank_agents(scores)
        keyword_summary: List[str] = []
        for agent in ranked:
            keyword_summary.extend(priority_hits.get(agent, []))
            keyword_summary.extend(standard_hits.get(agent, []))
        keyword_summary = list(dict.fromkeys(keyword_summary))
        return ranked, {
            "method": "keyword",
            "keywords": keyword_summary,
            "signals": signals,
        }

    return [], {"method": "keyword", "keywords": [], "signals": []}


def _keyword_route(user_message: str) -> List[str]:
    """Backwards-compatible keyword-only route output."""
    agents, _ = _keyword_route_with_meta(user_message)
    return agents


async def _llm_route(user_message: str, openai_client, model: str) -> List[str]:
    """LLM routing fallback for ambiguous requests."""
    try:
        response = openai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": ROUTER_PROMPT.format(user_message=user_message)}],
            max_tokens=80,
            temperature=0,
        )
        result = response.choices[0].message.content.strip().lower()
        agents = [a.strip() for a in re.split(r"[,\n]+", result)]
        agents = [a for a in agents if a in AGENTS]
        return agents[:3] if agents else ["messages"]
    except Exception:
        return ["messages"]


async def _llm_route_with_meta(user_message: str, openai_client, model: str) -> Tuple[List[str], Dict[str, Any]]:
    agents = await _llm_route(user_message, openai_client, model)
    return agents, {"method": "llm", "keywords": [], "signals": []}


async def route_to_agents_with_meta(user_message: str, openai_client, model: str) -> Dict[str, Any]:
    """Hybrid router with metadata for diagnostics."""
    keyword_agents, meta = _keyword_route_with_meta(user_message)
    if keyword_agents:
        return {"agents": keyword_agents, **meta}

    llm_agents, llm_meta = await _llm_route_with_meta(user_message, openai_client, model)
    return {"agents": llm_agents, **llm_meta}


async def route_to_agents(user_message: str, openai_client, model: str) -> List[str]:
    """Hybrid router: keyword first, LLM fallback."""
    routed = await route_to_agents_with_meta(user_message, openai_client, model)
    return routed["agents"]

def get_agent_tools(agent_names: List[str], all_tools: List[dict]) -> List[dict]:
    """Filter tool schemas by routed agents plus always-on core tools."""
    tool_names = set(CORE_TOOLS)
    for name in agent_names:
        if name in AGENTS:
            tool_names.update(AGENTS[name]["tools"])
    return [tool for tool in all_tools if tool["function"]["name"] in tool_names]


def get_agent_system_prompt(agent_names: List[str], current_time: str) -> str:
    """Build focused system prompt from selected agents."""
    if len(agent_names) == 1:
        agent = AGENTS[agent_names[0]]
        return (
            f"{agent['system']}\n\n"
            f"{GLOBAL_TOOL_POLICY}\n"
            f"Current time: {current_time}"
        )

    parts = [f"- {AGENTS[name]['system']}" for name in agent_names]
    return (
        f"You are a multi-capable Telegram assistant. Current time: {current_time}.\n\n"
        f"Your active capabilities:\n{chr(10).join(parts)}\n\n"
        f"{GLOBAL_TOOL_POLICY}\n"
        "Use available tools. Be concise."
    )
