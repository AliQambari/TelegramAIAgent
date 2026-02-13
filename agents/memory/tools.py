"""Memory-domain tools."""

from services.telegram.assistant_api import (
    delete_memory,
    list_memories,
    recall_memory,
    save_memory,
    search_memories,
)

TOOL_FUNCTIONS = {
    "save_memory": save_memory,
    "recall_memory": recall_memory,
    "list_memories": list_memories,
    "search_memories": search_memories,
    "delete_memory": delete_memory,
}

__all__ = [
    "save_memory",
    "recall_memory",
    "list_memories",
    "search_memories",
    "delete_memory",
    "TOOL_FUNCTIONS",
]

