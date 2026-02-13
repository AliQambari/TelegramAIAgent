"""Utility tools."""

from services.telegram.assistant_api import (
    analyze_image_groq,
    get_weather,
    summarize_chat,
    text_to_speech,
    text_to_speech_edge,
    transcribe_voice,
    transcribe_voice_google,
    transcribe_voice_mistral,
    translate_text,
)

from agents.memory.tools import list_memories
from agents.schedule.tools import list_scheduled_tasks


async def get_dashboard() -> str:
    """Return a unified snapshot of memories and schedules."""
    try:
        result = "Your Dashboard\n\n"

        memories = await list_memories()
        result += "Memories:\n"
        if "No memories" in memories:
            result += "  No memories saved\n"
        else:
            memory_lines = memories.split("\n")
            result += "\n".join(memory_lines[:10])
            if len(memory_lines) > 10:
                result += f"\n  ... and {len(memory_lines) - 10} more\n"

        result += "\n\n"

        tasks = await list_scheduled_tasks()
        result += "Scheduled Tasks:\n"
        if "No scheduled" in tasks:
            result += "  No scheduled tasks\n"
        else:
            task_lines = tasks.split("\n")
            result += "\n".join(task_lines[:10])
            if len(task_lines) > 10:
                result += f"\n  ... and {len(task_lines) - 10} more\n"

        result += "\n\nChannel Schedules:\n"
        result += "  Use /ai list channel schedules for specific chat\n"

        return result.strip()
    except Exception as e:
        return f"Error getting dashboard: {str(e)}"

TOOL_FUNCTIONS = {
    "translate_text": translate_text,
    "get_weather": get_weather,
    "summarize_chat": summarize_chat,
    "get_dashboard": get_dashboard,
}


__all__ = [
    "translate_text",
    "get_weather",
    "summarize_chat",
    "get_dashboard",
    "transcribe_voice",
    "transcribe_voice_google",
    "transcribe_voice_mistral",
    "text_to_speech",
    "text_to_speech_edge",
    "analyze_image_groq",
    "TOOL_FUNCTIONS",
]

