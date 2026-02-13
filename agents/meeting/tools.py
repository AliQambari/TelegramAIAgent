"""Meeting and follow-up intelligence tools."""

from typing import List, Optional, Tuple, Union

from agents.schedule.tools import schedule_action
from services.telegram import assistant_api, messaging_api


def _sender_name(msg) -> str:
    sender = getattr(msg, "sender", None)
    if not sender:
        return "Unknown"
    if getattr(sender, "title", None):
        return sender.title
    first_name = getattr(sender, "first_name", "") or ""
    last_name = getattr(sender, "last_name", "") or ""
    username = getattr(sender, "username", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    if full_name:
        return full_name
    if username:
        return f"@{username}"
    return "Unknown"


async def _build_transcript(chat_id: Union[int, str], limit: int) -> Tuple[str, Optional[str]]:
    client = messaging_api.client
    if client is None:
        return "", "Telegram client is not initialized."

    try:
        entity = await client.get_entity(chat_id)
        messages = await client.get_messages(entity, limit=max(5, min(limit, 300)))
    except Exception as e:
        return "", f"Could not fetch chat history: {e}"

    rows: List[str] = []
    for msg in reversed(messages):
        text = (msg.message or "").strip()
        if not text:
            continue
        rows.append(f"[{msg.id}] {_sender_name(msg)}: {text}")

    if not rows:
        return "", "No text messages found in this range."

    transcript = "\n".join(rows)
    if len(transcript) > 12000:
        transcript = transcript[-12000:]
    return transcript, None


def _heuristic_action_items(transcript: str) -> str:
    keywords = (
        "todo",
        "to do",
        "action",
        "need to",
        "should",
        "must",
        "please",
        "follow up",
        "deadline",
        "باید",
        "پیگیری",
        "کار",
    )

    lines = []
    for row in transcript.splitlines():
        lowered = row.lower()
        if any(word in lowered for word in keywords):
            lines.append(f"- {row}")
        if len(lines) >= 12:
            break

    if not lines:
        return "No action-like items found with heuristic scan."
    return "Action items (heuristic):\n" + "\n".join(lines)


def _get_active_model() -> Optional[str]:
    getter = getattr(assistant_api, "current_model_ref", None)
    if callable(getter):
        try:
            return getter()
        except Exception:
            return None
    return None


async def extract_action_items(
    chat_id: Union[int, str],
    limit: int = 80,
    language: str = "English",
) -> str:
    """Extract concrete action items from recent chat messages."""
    transcript, error = await _build_transcript(chat_id, limit)
    if error:
        return error

    model = _get_active_model()
    llm = getattr(assistant_api, "openai_client", None)
    if not llm or not model:
        return _heuristic_action_items(transcript)

    prompt = (
        "Extract action items from this chat transcript.\n"
        "Output a concise bullet list. For each item include:\n"
        "1) owner if clear, 2) action, 3) due date/time if mentioned.\n"
        f"Language: {language}.\n"
        "If no action items exist, output exactly: No action items found.\n\n"
        f"Transcript:\n{transcript}"
    )

    try:
        response = llm.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You extract action items from conversations."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        content = (response.choices[0].message.content or "").strip()
        return content or "No action items found."
    except Exception as e:
        return f"Action extraction failed: {e}\n\n{_heuristic_action_items(transcript)}"


async def build_meeting_brief(
    chat_id: Union[int, str],
    limit: int = 80,
    language: str = "English",
) -> str:
    """Generate a short meeting brief plus extracted action items."""
    summary = await assistant_api.summarize_chat(chat_id=chat_id, limit=limit, language=language)
    actions = await extract_action_items(chat_id=chat_id, limit=limit, language=language)
    return f"Meeting Brief\n\nSummary:\n{summary}\n\nAction Items:\n{actions}"


async def schedule_action_item(
    chat_id: Union[int, str],
    action_text: str,
    run_time_str: str,
) -> str:
    """
    Schedule a follow-up reminder message for an extracted action item.
    run_time_str must be ISO datetime (e.g., 2026-02-12T09:30:00).
    """
    reminder = f"Reminder: {action_text}"
    return await schedule_action(
        action_name="send_message",
        run_time_str=run_time_str,
        action_kwargs={"chat_id": chat_id, "message": reminder},
    )


TOOL_FUNCTIONS = {
    "extract_action_items": extract_action_items,
    "build_meeting_brief": build_meeting_brief,
    "schedule_action_item": schedule_action_item,
}

__all__ = [
    "extract_action_items",
    "build_meeting_brief",
    "schedule_action_item",
    "TOOL_FUNCTIONS",
]

