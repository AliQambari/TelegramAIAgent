"""Centralized function registry and validation helpers."""

from typing import Awaitable, Callable, Dict, Iterable, List, Sequence, Set, Tuple

from agents.code import TOOL_FUNCTIONS as CODE_TOOL_FUNCTIONS
from agents.contacts import TOOL_FUNCTIONS as CONTACTS_TOOL_FUNCTIONS
from agents.documents import TOOL_FUNCTIONS as DOCUMENTS_TOOL_FUNCTIONS
from agents.drive import TOOL_FUNCTIONS as DRIVE_TOOL_FUNCTIONS
from agents.executor import TOOL_FUNCTIONS as EXECUTOR_TOOL_FUNCTIONS
from agents.files import TOOL_FUNCTIONS as FILES_TOOL_FUNCTIONS
from agents.groups import TOOL_FUNCTIONS as GROUPS_TOOL_FUNCTIONS
from agents.internet import TOOL_FUNCTIONS as INTERNET_TOOL_FUNCTIONS
from agents.meeting import TOOL_FUNCTIONS as MEETING_TOOL_FUNCTIONS
from agents.memory import TOOL_FUNCTIONS as MEMORY_TOOL_FUNCTIONS
from agents.messages import TOOL_FUNCTIONS as MESSAGES_TOOL_FUNCTIONS
from agents.observability import TOOL_FUNCTIONS as OBSERVABILITY_TOOL_FUNCTIONS
from agents.persian import TOOL_FUNCTIONS as PERSIAN_TOOL_FUNCTIONS
from agents.profile import TOOL_FUNCTIONS as PROFILE_TOOL_FUNCTIONS
from agents.schedule import TOOL_FUNCTIONS as SCHEDULE_TOOL_FUNCTIONS
from agents.utility import TOOL_FUNCTIONS as UTILITY_TOOL_FUNCTIONS
from agents.workflow import TOOL_FUNCTIONS as WORKFLOW_TOOL_FUNCTIONS

ToolCallable = Callable[..., Awaitable[str]]
ToolMap = Dict[str, ToolCallable]

TOOL_GROUPS: Dict[str, ToolMap] = {
    "memory": MEMORY_TOOL_FUNCTIONS,
    "internet": INTERNET_TOOL_FUNCTIONS,
    "messages": MESSAGES_TOOL_FUNCTIONS,
    "groups": GROUPS_TOOL_FUNCTIONS,
    "contacts": CONTACTS_TOOL_FUNCTIONS,
    "executor": EXECUTOR_TOOL_FUNCTIONS,
    "profile": PROFILE_TOOL_FUNCTIONS,
    "files": FILES_TOOL_FUNCTIONS,
    "documents": DOCUMENTS_TOOL_FUNCTIONS,
    "drive": DRIVE_TOOL_FUNCTIONS,
    "schedule": SCHEDULE_TOOL_FUNCTIONS,
    "workflow": WORKFLOW_TOOL_FUNCTIONS,
    "meeting": MEETING_TOOL_FUNCTIONS,
    "observability": OBSERVABILITY_TOOL_FUNCTIONS,
    "persian": PERSIAN_TOOL_FUNCTIONS,
    "code": CODE_TOOL_FUNCTIONS,
    "utility": UTILITY_TOOL_FUNCTIONS,
}


def build_function_map(groups: Dict[str, ToolMap]) -> ToolMap:
    """Build a deduplicated function map from grouped tool maps."""
    function_map: ToolMap = {}
    duplicates: List[Tuple[str, str, str]] = []

    for group_name, group_tools in groups.items():
        for tool_name, tool_func in group_tools.items():
            if tool_name in function_map and function_map[tool_name] is not tool_func:
                owner = next(
                    owner_name
                    for owner_name, owner_tools in groups.items()
                    if tool_name in owner_tools and owner_tools[tool_name] is function_map[tool_name]
                )
                duplicates.append((tool_name, owner, group_name))
                continue
            function_map[tool_name] = tool_func

    if duplicates:
        duplicate_rows = ", ".join(
            f"{tool}({left} vs {right})" for tool, left, right in duplicates
        )
        raise RuntimeError(f"Duplicate tool registrations detected: {duplicate_rows}")

    return function_map


FUNCTION_MAP: ToolMap = build_function_map(TOOL_GROUPS)


def _tool_names_from_schemas(tool_schemas: Sequence[dict]) -> List[str]:
    names: List[str] = []
    for schema in tool_schemas:
        function_block = schema.get("function", {})
        name = function_block.get("name")
        if not name:
            continue
        names.append(name)
    return names


def validate_tool_schemas(
    tool_schemas: Sequence[dict],
    function_map: ToolMap,
) -> Tuple[List[str], List[str]]:
    """Return duplicate and missing tool names detected in schema list."""
    names = _tool_names_from_schemas(tool_schemas)
    seen = set()
    duplicates: List[str] = []

    for name in names:
        if name in seen and name not in duplicates:
            duplicates.append(name)
        seen.add(name)

    missing = sorted(name for name in set(names) if name not in function_map)
    return sorted(duplicates), missing


def assert_tool_schemas(
    tool_schemas: Sequence[dict],
    function_map: ToolMap,
) -> None:
    """Raise RuntimeError if tool schemas and function map are inconsistent."""
    duplicates, missing = validate_tool_schemas(tool_schemas, function_map)
    errors: List[str] = []

    if duplicates:
        errors.append(f"duplicate tool schemas: {', '.join(duplicates)}")
    if missing:
        errors.append(f"schemas without registered functions: {', '.join(missing)}")

    if errors:
        raise RuntimeError("Invalid tool registry: " + " | ".join(errors))


def validate_group_alignment(
    schema_groups: Dict[str, Sequence[dict]],
    tool_groups: Dict[str, ToolMap],
) -> Dict[str, Dict[str, List[str]]]:
    """Return per-group schema/function drift details."""
    results: Dict[str, Dict[str, List[str]]] = {}
    all_groups = sorted(set(schema_groups) | set(tool_groups))

    for group in all_groups:
        schema_names: Set[str] = set(_tool_names_from_schemas(schema_groups.get(group, [])))
        function_names: Set[str] = set(tool_groups.get(group, {}).keys())
        results[group] = {
            "missing_in_schemas": sorted(function_names - schema_names),
            "missing_in_functions": sorted(schema_names - function_names),
        }

    return results


def assert_group_alignment(
    schema_groups: Dict[str, Sequence[dict]],
    tool_groups: Dict[str, ToolMap],
) -> None:
    """Raise RuntimeError when schema groups and function groups drift."""
    drift = validate_group_alignment(schema_groups, tool_groups)
    violations: List[str] = []
    for group, details in drift.items():
        if details["missing_in_schemas"]:
            violations.append(
                f"{group}: missing schema entries for {', '.join(details['missing_in_schemas'])}"
            )
        if details["missing_in_functions"]:
            violations.append(
                f"{group}: missing function registrations for "
                f"{', '.join(details['missing_in_functions'])}"
            )

    if violations:
        raise RuntimeError("Invalid tool group ownership: " + " | ".join(violations))


def validate_agent_config(
    agent_config: Dict[str, dict],
    function_map: ToolMap,
) -> List[str]:
    """Return unknown tool names declared in multi-agent routing config."""
    unknown_tools = set()
    for config in agent_config.values():
        for tool_name in config.get("tools", []):
            if tool_name not in function_map:
                unknown_tools.add(tool_name)
    return sorted(unknown_tools)


def assert_agent_config(
    agent_config: Dict[str, dict],
    function_map: ToolMap,
) -> None:
    """Raise RuntimeError when multi-agent routing references unknown tools."""
    unknown_tools = validate_agent_config(agent_config, function_map)
    if unknown_tools:
        raise RuntimeError(
            "Invalid multi-agent config. Unknown tools: " + ", ".join(unknown_tools)
        )


def validate_core_tools(core_tools: Iterable[str], function_map: ToolMap) -> List[str]:
    """Return missing core tool names."""
    return sorted(tool_name for tool_name in core_tools if tool_name not in function_map)


def assert_core_tools(core_tools: Iterable[str], function_map: ToolMap) -> None:
    """Raise RuntimeError when core routing tools are not registered."""
    missing = validate_core_tools(core_tools, function_map)
    if missing:
        raise RuntimeError("Missing core tools in registry: " + ", ".join(missing))
