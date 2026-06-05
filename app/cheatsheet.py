"""Cheatsheet and help text builders for bot commands."""

from dataclasses import dataclass
from typing import Dict, Iterable, Sequence, Tuple

from core.router import AGENTS


CommandItem = Tuple[str, str]


COMMAND_INVENTORY: Tuple[CommandItem, ...] = (
    ("/openrouter <model>", "switch active model provider to OpenRouter"),
    ("/groq <model>", "switch active model provider to Groq"),
    ("/mistral <model>", "switch active model provider to Mistral"),
    ("/whichmodel", "show live model lists from providers"),
    ("/ai <request>", "multi-agent execution with tool calling"),
    ("/answer [flags]", "reply-aware polished Q&A"),
    ("/english [instruction]", "English-learning coach for replied text"),
    ("/remind <when> to <text>", "fast deterministic reminder"),
    ("/reminders", "list saved reminders"),
    ("/reminder cancel <task_id>", "cancel a reminder"),
    ("/reminder snooze <task_id> <duration>", "postpone a reminder"),
    ("/fwd <request>", "fast channel forwarding commands (also supports `.fwd`)"),
    ("/ud <request>", "fast Google Drive commands (also supports `.ud`)"),
    ("/dbx <request>", "fast Dropbox commands (also supports `.dropbox`)"),
    ("/unreadchats [limit]", "list chats that currently have unread messages"),
    ("/anon add <chat_id>", "add a relay source chat for current control chat"),
    ("/anon remove <chat_id>", "remove one relay source chat from current control chat"),
    ("/anon list", "list active relay source chats for current control chat"),
    ("/anon clear", "remove all relay source chats for current control chat"),
    ("/fetch <chat_id> [limit]", "fetch unread messages from target chat with msg IDs"),
    ("/send <chat_id> <text>", "send a direct message to target chat"),
    ("/reply <chat_id> <msg_id> <text>", "reply to a specific target message ID"),
    ("/dl <url>", "download media from supported links"),
    ("/dl audio <url>", "download audio only"),
    ("/link", "create a public link for replied media"),
    ("/stt [flags]", "speech to text for replied voice"),
    ("/tts [flags] [text]", "text to speech"),
    ("/speak [flags] [text]", "natural TTS alias for replied text"),
    ("/docx [scope]", "export replied/recent messages to DOCX"),
    ("/pdf [scope]", "export replied/recent messages to PDF"),
    ("/export [pdf|docx] [scope]", "export Telegram messages as a document"),
    ("/vision [prompt]", "analyze replied image"),
    ("/describe [prompt]", "alias for /vision"),
    ("/qrscan", "scan QR value(s) from replied image/file"),
    ("/qrencode <text>", "generate QR image from text"),
    ("/factcheck <claim>", "verify claim using web evidence + model analysis"),
    ("/health", "runtime health report"),
    ("/ctx", "show short-lived context snapshot"),
    ("/clearctx", "clear short-lived context"),
    ("/cheatsheet [topic]", "show focused command guide"),
    ("/help", "show concise command help"),
)


@dataclass(frozen=True)
class CheatSection:
    title: str
    lines: Tuple[str, ...]


CHEATSHEET_SECTIONS: Dict[str, CheatSection] = {
    "models": CheatSection(
        title="Model Commands",
        lines=(
            "`/openrouter <model>`",
            "`/groq <model>`",
            "`/mistral <model>`",
            "`/whichmodel`",
            "Set one active model before `/ai` if none is set.",
        ),
    ),
    "commands": CheatSection(
        title="All Commands",
        lines=tuple(),
    ),
    "ai": CheatSection(
        title="AI Orchestration",
        lines=(
            "`/ai <request>`",
            "`/ai agents=contacts,executor | send \\\"Hello\\\" to Ali and pin it`",
            "If target is ambiguous, reply with `/ai 1`, `/ai @username`, or `/ai <chat_id>`.",
            "Use this for cross-chat multi-step tasks and tool chaining.",
        ),
    ),
    "qa": CheatSection(
        title="Native Answer and English Coach",
        lines=(
            "Reply to a text message and run:",
            "`/answer` -> polished native-sounding answer",
            "`/answer -tts` -> answer plus natural voice note",
            "`/english` -> grammar/vocabulary/native phrasing coach",
            "`/english explain why this sounds wrong`",
            "`/speak` or `/say` -> read replied text as voice",
            "Requires an active model for `/answer` and `/english`.",
        ),
    ),
    "reminders": CheatSection(
        title="Reminder Commands",
        lines=(
            "`/remind in 30 minutes to stretch`",
            "`/remind in 2 hours to check invoices`",
            "`/remind tomorrow at 09:00 to call Ali`",
            "`/remind at 21:00 to review notes`",
            "`/remind 2026-06-10 14:30 to send report`",
            "`/reminders`",
            "`/reminder cancel <task_id>`",
            "`/reminder snooze <task_id> 10 minutes`",
            "`/ai remind me ...` still works for flexible model-routed wording.",
        ),
    ),
    "diag": CheatSection(
        title="Diagnostics Line",
        lines=(
            "Every `/ai` reply ends with `[diag]` metadata.",
            "`sel=<instant|fallback|manual>` route selector",
            "`route=<agents>` chosen agent set",
            "`llm=<n>` number of LLM calls",
            "`fn=<n>` number of tool calls",
            "`loaded=<base/peak>` tools exposed count",
            "`used=<tool1,tool2,...>` tools actually called",
            "`rms=<ms>` route latency, `tms=<ms>` total turn latency",
        ),
    ),
    "media": CheatSection(
        title="Media Commands",
        lines=(
            "`/dl <url>`",
            "`/dl audio <url>`",
            "`/link` (reply to a media message)",
            "`/stt` for STT (default: Groq Whisper)",
            "`/tts` for TTS (Groq or Edge)",
            "`/vision describe objects and text` (reply to image)",
            "`/describe ...` is alias of `/vision`",
            "`/qrscan` (reply to image/file with QR)",
            "`/qrencode <text>` (or reply to text)",
            "`/factcheck <claim>` (or reply to text message)",
            "Use `/cheatsheet stt` and `/cheatsheet tts` for full mode matrix.",
        ),
    ),
    "qr": CheatSection(
        title="QR Commands",
        lines=(
            "`/qrscan` (reply to image/file)",
            "`/qrencode <text>` (or reply to text)",
            "Examples:",
            "`/qrencode https://example.com`",
            "`/qrencode Hello world`",
            "Reply to an image containing QR and send `/qrscan`.",
        ),
    ),
    "factcheck": CheatSection(
        title="Fact Check Command",
        lines=(
            "`/factcheck <claim>`",
            "Or reply to a text message and send `/factcheck`.",
            "Pipeline: web search -> fetch top sources -> model verdict.",
            "Verdict labels: `supported`, `refuted`, `mixed`, `insufficient`.",
            "Use for quick verification, then open sources for final decisions.",
        ),
    ),
    "stt": CheatSection(
        title="Speech To Text (/stt)",
        lines=(
            "Reply to a voice/audio message and run `/stt ...`.",
            "Mode selection:",
            "`/stt` -> Groq Whisper (`whisper-large-v3`) [needs GROQ_API_KEY]",
            "`/stt -g` -> Google SpeechRecognition [needs ffmpeg + SpeechRecognition]",
            "`/stt -m` -> Mistral Voxtral (`voxtral-mini-latest`) [needs MISTRAL_API_KEY]",
            "If both `-m` and `-g` are present, Mistral wins.",
            "Language tokens accepted: `fa`, `en`, `ar`, `es`, `fr`, `de`, `tr`, `ru` (with or without leading `-`).",
            "Language behavior by backend:",
            "Whisper (`/stt`) currently ignores language flag in this handler.",
            "Google (`-g`) uses mapped locale; default is `fa-IR` when omitted.",
            "Mistral (`-m`) sends ISO language (`en`, `fa`, ...) when provided.",
            "If provider input is too large, STT auto-chunks audio and stitches transcript parts.",
            "`-txt` or `--txt` forces transcript delivery as `.txt` file.",
            "Long successful transcripts are automatically sent as `.txt`.",
            "Examples:",
            "`/stt`",
            "`/stt en`",
            "`/stt -g en`",
            "`/stt -g fa`",
            "`/stt -m en`",
            "`/stt -m fa`",
            "`/stt -txt`",
            "`/stt -m en -txt`",
        ),
    ),
    "tts": CheatSection(
        title="Text To Speech (/tts)",
        lines=(
            "Input source: reply to text OR inline text in command.",
            "Backend selection:",
            "`/tts ...` -> Groq TTS (`canopylabs/orpheus-v1-english`), English only",
            "`/tts -edge ...` -> Edge TTS (supports Persian + English)",
            "Voice flags: `-v male|m` or `-v female|f`.",
            "Language flags: `-fa` or `-en` (otherwise auto-detected from text).",
            "Groq voice mapping: male=`orion`, female/default=`autumn`.",
            "Edge voice mapping:",
            "FA male=`fa-IR-FaridNeural`, FA female/default=`fa-IR-DilaraNeural`.",
            "EN male=`en-US-GuyNeural`, EN female/default=`en-US-AriaNeural`.",
            "If Persian is requested without `-edge`, command returns an error.",
            "Examples:",
            "`/tts hello from groq`",
            "`/tts -v male hello from groq`",
            "`/tts -edge -en hello from edge`",
            "`/tts -edge -fa سلام`",
            "`/tts -edge -v male -fa سلام`",
            "`/tts` (while replying to a text message)",
            "`/speak` (natural alias while replying to text)",
            "`/say -edge -en hello`",
        ),
    ),
    "exports": CheatSection(
        title="Document Export Commands",
        lines=(
            "`/docx` while replying to a message -> DOCX for that message",
            "`/pdf` while replying to a message -> PDF for that message",
            "`/docx last 50` -> DOCX from recent chat messages",
            "`/pdf last 100` -> PDF from recent chat messages",
            "`/export pdf last 50`",
            "`/export docx last 50`",
            "`/docx last 25 title Meeting Notes`",
            "Maximum export size is capped to keep Telegram upload reliable.",
        ),
    ),
    "fwd": CheatSection(
        title="Forwarding Commands",
        lines=(
            "`/fwd list channels`",
            "`/fwd add @channel at 08:00 with 5 messages`",
            "`/fwd fetch one message from @channel with keyword discount`",
            "`/fwd deactivate @channel`",
            "`/fwd activate @channel`",
            "`/fwd remove @channel`",
            "Supports natural language and deterministic parsing first.",
        ),
    ),
    "ud": CheatSection(
        title="Drive Commands",
        lines=(
            "`/ud list folders`",
            "`/ud list files in Photos`",
            "`/ud upload this to Photos` (reply to media)",
            "`/ud download report.pdf from Documents`",
            "`/ud delete report.pdf from Documents`",
            "`/ud delete folder Photos`",
            "Supports natural language and deterministic parsing first.",
        ),
    ),
    "dbx": CheatSection(
        title="Dropbox Commands",
        lines=(
            "`/dbx list folders`",
            "`/dbx list files in Photos`",
            "`/dbx upload this to Photos` (reply to media)",
            "`/dbx download report.pdf from Documents`",
            "`/dbx delete report.pdf from Documents`",
            "`/dbx delete folder Photos`",
            "Uses Dropbox `/Telegram/` as the root folder.",
            "Requires `DROPBOX_ACCESS_TOKEN` in `.env`.",
        ),
    ),
    "anon": CheatSection(
        title="Anonymous Relay Commands",
        lines=(
            "`/unreadchats [limit]`",
            "`/anon add <chat_id>`",
            "`/anon remove <chat_id>`",
            "`/anon list`",
            "`/anon clear`",
            "`/fetch <chat_id> [limit]` (unread only)",
            "`/send <chat_id> <text>`",
            "`/reply <chat_id> <msg_id> <text>`",
            "Relay targets are persisted and reloaded after restart.",
            "Mirrored format: `[chat:<id> msg:<id> from:<user>] <text>`",
        ),
    ),
    "documents": CheatSection(
        title="Documents via /ai",
        lines=(
            "`/ai create chat digest for last 200 messages`",
            "`/ai extract decisions from this chat (last 120)`",
            "`/ai extract text from this replied pdf`",
            "`/ai send digest file of this chat to @manager`",
        ),
    ),
    "workflow": CheatSection(
        title="Workflow via /ai",
        lines=(
            "`/ai do this step by step: resolve @ali, send hello, pin it`",
            "`/ai preview workflow steps before execution`",
            "Use for deterministic multi-step actions.",
        ),
    ),
    "executor": CheatSection(
        title="Cross-Chat Execution via /ai",
        lines=(
            "`/ai send message to Ali @PurplePuzzle and pin it`",
            "`/ai go to Summarizer bot then send /start and bring reply here`",
            "Best for bot interactions and chained actions across chats.",
        ),
    ),
    "meeting": CheatSection(
        title="Meeting via /ai",
        lines=(
            "`/ai extract action items from this chat (last 120)`",
            "`/ai schedule action item 'send proposal' at 2026-02-12T09:30:00`",
        ),
    ),
    "observability": CheatSection(
        title="Observability",
        lines=(
            "`/health` for runtime diagnostics",
            "`/ctx` to inspect short-lived context",
            "`/clearctx` to reset short-lived context",
            "`/ai run runtime health report`",
            "`/ai show context snapshot for this chat`",
        ),
    ),
    "context": CheatSection(
        title="Context and Clarification",
        lines=(
            "Reply to a message before `/ai` to anchor message_id and content.",
            "`/ctx` shows last_target_chat_id and last_message_id references.",
            "When user says 'it/that/there', resolver uses last context snapshot.",
            "Use `/clearctx` if you want a clean slate.",
        ),
    ),
    "agents": CheatSection(
        title="Available Agents",
        lines=tuple(),
    ),
}


CHEATSHEET_ALIASES: Dict[str, str] = {
    "all": "commands",
    "cmd": "commands",
    "commands": "commands",
    "command": "commands",
    "model": "models",
    "provider": "models",
    "providers": "models",
    "answer": "qa",
    "qa": "qa",
    "english": "qa",
    "coach": "qa",
    "native": "qa",
    "remind": "reminders",
    "reminder": "reminders",
    "reminders": "reminders",
    "tasks": "reminders",
    "route": "diag",
    "routing": "diag",
    "diagnostic": "diag",
    "diagnostics": "diag",
    "health": "observability",
    "obs": "observability",
    "doc": "documents",
    "docs": "documents",
    "docx": "exports",
    "pdf": "exports",
    "export": "exports",
    "exports": "exports",
    "flow": "workflow",
    "wf": "workflow",
    "exec": "executor",
    "xchat": "executor",
    "drive": "ud",
    "dropbox": "dbx",
    "dbx": "dbx",
    "anon": "anon",
    "anonymous": "anon",
    "relay": "anon",
    "inbox": "anon",
    "unread": "anon",
    "folder": "ud",
    "folders": "ud",
    "channel": "fwd",
    "forward": "fwd",
    "forwarding": "fwd",
    "speech": "stt",
    "speech-to-text": "stt",
    "speech_to_text": "stt",
    "whisper": "stt",
    "voxtral": "stt",
    "google-stt": "stt",
    "google_stt": "stt",
    "stt": "stt",
    "text-to-speech": "tts",
    "text_to_speech": "tts",
    "edge": "tts",
    "edge-tts": "tts",
    "edge_tts": "tts",
    "tts": "tts",
    "speak": "tts",
    "say": "tts",
    "readaloud": "tts",
    "vision": "media",
    "link": "media",
    "dl": "media",
    "qr": "qr",
    "qrcode": "qr",
    "qrscan": "qr",
    "qrencode": "qr",
    "fact": "factcheck",
    "factcheck": "factcheck",
    "verify": "factcheck",
    "verification": "factcheck",
}


TOPIC_ORDER: Tuple[str, ...] = (
    "commands",
    "models",
    "ai",
    "qa",
    "reminders",
    "diag",
    "media",
    "qr",
    "factcheck",
    "stt",
    "tts",
    "exports",
    "fwd",
    "ud",
    "dbx",
    "anon",
    "documents",
    "workflow",
    "executor",
    "meeting",
    "observability",
    "context",
    "agents",
)


def _normalize_topic(topic: str) -> str:
    normalized = (topic or "").strip().lower()
    return CHEATSHEET_ALIASES.get(normalized, normalized)


def _command_lines(items: Iterable[CommandItem]) -> Tuple[str, ...]:
    return tuple(f"`{cmd}` - {desc}" for cmd, desc in items)


def _agent_lines() -> Tuple[str, ...]:
    ordered = sorted(AGENTS.keys())
    return tuple(f"`{name}`" for name in ordered)


def _render_section(topic: str) -> str:
    if topic == "commands":
        lines = _command_lines(COMMAND_INVENTORY)
        section = CHEATSHEET_SECTIONS[topic]
    elif topic == "agents":
        lines = _agent_lines()
        section = CHEATSHEET_SECTIONS[topic]
    else:
        section = CHEATSHEET_SECTIONS[topic]
        lines = section.lines

    output = [f"Cheatsheet: {section.title}", ""]
    output.extend(f"- {line}" for line in lines)
    output.append("")
    output.append("Tip: `/cheatsheet <topic>` for focused help")
    return "\n".join(output)


def build_cheatsheet_text(topic: str = "") -> str:
    """Return cheatsheet text with topic-based coverage."""
    normalized = _normalize_topic(topic)

    if not normalized:
        topics = ", ".join(TOPIC_ORDER)
        top_commands = ", ".join(cmd for cmd, _ in COMMAND_INVENTORY[:9])
        return (
            "Telegram Agent Cheatsheet\n\n"
            f"Topics: {topics}\n"
            "Use: `/cheatsheet <topic>`\n\n"
            "Start here:\n"
            "- `/cheatsheet commands` for complete command inventory\n"
            "- `/cheatsheet ai` for multi-agent usage patterns\n"
            "- `/cheatsheet qa` for polished answers, English coaching, and voice replies\n"
            "- `/cheatsheet fwd`, `/cheatsheet ud`, and `/cheatsheet dbx` for fast deterministic command paths\n"
            "- `/cheatsheet anon` for cross-chat unread relay and direct send/reply\n"
            "- `/cheatsheet stt` for full Whisper/Google/Voxtral matrix\n"
            "- `/cheatsheet tts` for full Groq/Edge voice matrix\n"
            "- `/cheatsheet media` for /dl /vision /link overview\n"
            "- `/cheatsheet exports` for DOCX/PDF message exports\n"
            "- `/cheatsheet reminders` for fast reminder commands\n"
            "- `/cheatsheet qr` for QR scan/encode commands\n"
            "- `/cheatsheet factcheck` for claim verification flow\n"
            "- `/cheatsheet diag` to read [diag] fields\n\n"
            f"Quick command set: {top_commands}"
        )

    if normalized not in CHEATSHEET_SECTIONS:
        known = ", ".join(TOPIC_ORDER)
        return (
            f"Unknown cheatsheet topic: {normalized}\n"
            f"Try one of: {known}\n"
            "Examples: `/cheatsheet commands`, `/cheatsheet fwd`, `/cheatsheet ud`"
        )

    return _render_section(normalized)


def build_help_text() -> str:
    """Return concise `/help` text."""
    return (
        "**AI Telegram Assistant**\n\n"
        "**Core**\n"
        "`/ai <request>` - multi-agent tool execution\n"
        "`/answer` - polished reply-aware Q&A\n"
        "`/english` - English-learning coach for replied text\n"
        "`/remind in 30 minutes to stretch` - save reminder\n"
        "`/reminders` - list reminders\n"
        "`/fwd <request>` - fast forwarding commands\n"
        "`/ud <request>` - fast Drive commands\n"
        "`/dbx <request>` - fast Dropbox commands\n\n"
        "**Exports**\n"
        "`/docx`, `/pdf` - export replied message\n"
        "`/docx last 50`, `/pdf last 50` - export recent messages\n\n"
        "**Relay**\n"
        "`/unreadchats [limit]`, `/anon add <chat_id>`, `/anon remove <chat_id>`\n"
        "`/anon list`, `/anon clear`\n"
        "`/fetch <chat_id> [limit]`, `/send <chat_id> <text>`, `/reply <chat_id> <msg_id> <text>`\n\n"
        "**Models**\n"
        "`/openrouter <model>`\n"
        "`/groq <model>`\n"
        "`/mistral <model>`\n"
        "`/whichmodel`\n\n"
        "**Media**\n"
        "`/dl <url>` | `/dl audio <url>`\n"
        "`/link` (reply to media)\n"
        "`/stt` (reply to voice)\n"
        "`/tts` (reply or text)\n"
        "`/speak` or `/say` (natural TTS aliases)\n"
        "`/vision` or `/describe` (reply to image)\n"
        "`/qrscan` (reply to image/file)\n"
        "`/qrencode <text>` (or reply to text)\n"
        "`/factcheck <claim>` (or reply to text)\n"
        "Deep guides: `/cheatsheet stt` and `/cheatsheet tts`\n\n"
        "**Runtime**\n"
        "`/health`, `/ctx`, `/clearctx`\n"
        "`/cheatsheet [topic]` - full modular command guides\n\n"
        "Best start: `/cheatsheet commands`"
    )


__all__ = ["build_cheatsheet_text", "build_help_text"]
