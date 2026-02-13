"""Composed OpenAI tool schemas for all agents."""

from typing import Any, Dict, List, Sequence

from agents.code import CODE_TOOL_SCHEMAS
from agents.contacts import CONTACTS_TOOL_SCHEMAS
from agents.documents import DOCUMENTS_TOOL_SCHEMAS
from agents.drive import DRIVE_TOOL_SCHEMAS
from agents.executor import EXECUTOR_TOOL_SCHEMAS
from agents.files import FILES_TOOL_SCHEMAS
from agents.groups import GROUPS_TOOL_SCHEMAS
from agents.internet import INTERNET_TOOL_SCHEMAS
from agents.meeting import MEETING_TOOL_SCHEMAS
from agents.memory import MEMORY_TOOL_SCHEMAS
from agents.messages import MESSAGES_TOOL_SCHEMAS
from agents.observability import OBSERVABILITY_TOOL_SCHEMAS
from agents.persian import PERSIAN_TOOL_SCHEMAS
from agents.profile import PROFILE_TOOL_SCHEMAS
from agents.schedule import SCHEDULE_TOOL_SCHEMAS
from agents.utility import UTILITY_TOOL_SCHEMAS
from agents.workflow import WORKFLOW_TOOL_SCHEMAS

TOOL_SCHEMA_GROUPS: Dict[str, Sequence[Dict[str, Any]]] = {
    "memory": MEMORY_TOOL_SCHEMAS,
    "internet": INTERNET_TOOL_SCHEMAS,
    "messages": MESSAGES_TOOL_SCHEMAS,
    "groups": GROUPS_TOOL_SCHEMAS,
    "contacts": CONTACTS_TOOL_SCHEMAS,
    "executor": EXECUTOR_TOOL_SCHEMAS,
    "profile": PROFILE_TOOL_SCHEMAS,
    "files": FILES_TOOL_SCHEMAS,
    "documents": DOCUMENTS_TOOL_SCHEMAS,
    "drive": DRIVE_TOOL_SCHEMAS,
    "schedule": SCHEDULE_TOOL_SCHEMAS,
    "workflow": WORKFLOW_TOOL_SCHEMAS,
    "meeting": MEETING_TOOL_SCHEMAS,
    "observability": OBSERVABILITY_TOOL_SCHEMAS,
    "persian": PERSIAN_TOOL_SCHEMAS,
    "code": CODE_TOOL_SCHEMAS,
    "utility": UTILITY_TOOL_SCHEMAS,
}

TOOLS: List[Dict[str, Any]] = []
for group_schemas in TOOL_SCHEMA_GROUPS.values():
    TOOLS.extend(group_schemas)

__all__ = ["TOOL_SCHEMA_GROUPS", "TOOLS"]
