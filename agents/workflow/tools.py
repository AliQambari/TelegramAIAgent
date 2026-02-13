"""Workflow orchestration tools for deterministic multi-step execution."""

from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

ToolCallable = Callable[..., Awaitable[str]]

_function_map: Dict[str, ToolCallable] = {}
MAX_STEPS = 8
BLOCKED_TOOLS = {
    "run_workflow_steps",
    "preview_workflow_steps",
}


def set_function_map(function_map: Dict[str, ToolCallable]) -> None:
    """Bind the global function map for workflow execution."""
    global _function_map
    _function_map = dict(function_map)


def _normalize_steps(steps: List[dict]) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if not isinstance(steps, list) or not steps:
        return [], "steps must be a non-empty list"
    if len(steps) > MAX_STEPS:
        return [], f"too many steps: {len(steps)} (max {MAX_STEPS})"

    normalized: List[Dict[str, Any]] = []
    for idx, raw_step in enumerate(steps, start=1):
        if not isinstance(raw_step, dict):
            return [], f"step {idx}: each step must be an object"

        tool_name = (
            raw_step.get("tool")
            or raw_step.get("name")
            or raw_step.get("function")
        )
        if not isinstance(tool_name, str) or not tool_name.strip():
            return [], f"step {idx}: missing tool/function name"
        tool_name = tool_name.strip()

        args = raw_step.get("args")
        if args is None:
            args = raw_step.get("kwargs")
        if args is None:
            args = {}
        if not isinstance(args, dict):
            return [], f"step {idx}: args/kwargs must be an object"

        normalized.append({"tool": tool_name, "args": args})

    return normalized, None


def _is_error_text(result_text: str) -> bool:
    lowered = result_text.lower()
    return (
        lowered.startswith("error")
        or lowered.startswith("failed")
        or lowered.startswith("function")
        or lowered.startswith("exception")
        or "not found" in lowered
        or "❌" in result_text
    )


async def preview_workflow_steps(steps: List[dict]) -> str:
    """Validate and preview a proposed workflow without executing it."""
    normalized, error = _normalize_steps(steps)
    if error:
        return f"Invalid workflow: {error}"

    if not _function_map:
        return "Workflow runtime is not initialized with function map."

    lines = [f"Workflow preview ({len(normalized)} steps):"]
    for idx, step in enumerate(normalized, start=1):
        tool_name = step["tool"]
        if tool_name in BLOCKED_TOOLS:
            status = "blocked (meta tool recursion is not allowed)"
        elif tool_name not in _function_map:
            status = "invalid (tool not registered)"
        else:
            status = "ok"
        lines.append(f"{idx}. {tool_name} -> {status}")

    return "\n".join(lines)


async def run_workflow_steps(steps: List[dict], stop_on_error: bool = True) -> str:
    """Run a validated list of tool calls in sequence."""
    normalized, error = _normalize_steps(steps)
    if error:
        return f"Invalid workflow: {error}"

    if not _function_map:
        return "Workflow runtime is not initialized with function map."

    lines = [f"Workflow execution ({len(normalized)} steps):"]
    executed = 0
    failures = 0

    for idx, step in enumerate(normalized, start=1):
        tool_name = step["tool"]
        args = step["args"]

        if tool_name in BLOCKED_TOOLS:
            failures += 1
            lines.append(
                f"{idx}. {tool_name}: blocked (cannot execute workflow meta tools inside workflow)"
            )
            if stop_on_error:
                lines.append("Execution stopped due to blocked step.")
                break
            continue

        func = _function_map.get(tool_name)
        if func is None:
            failures += 1
            lines.append(f"{idx}. {tool_name}: failed (tool is not registered)")
            if stop_on_error:
                lines.append("Execution stopped due to invalid tool.")
                break
            continue

        try:
            result = await func(**args)
            executed += 1
            result_text = str(result).strip()
            if len(result_text) > 220:
                result_text = result_text[:217] + "..."
            lines.append(f"{idx}. {tool_name}: {result_text}")

            if stop_on_error and _is_error_text(result_text):
                failures += 1
                lines.append("Execution stopped because the tool returned an error.")
                break
        except Exception as e:
            failures += 1
            lines.append(f"{idx}. {tool_name}: exception ({e})")
            if stop_on_error:
                lines.append("Execution stopped due to exception.")
                break

    lines.append(f"Summary: executed={executed}, failures={failures}")
    return "\n".join(lines)


TOOL_FUNCTIONS = {
    "preview_workflow_steps": preview_workflow_steps,
    "run_workflow_steps": run_workflow_steps,
}


__all__ = [
    "set_function_map",
    "preview_workflow_steps",
    "run_workflow_steps",
    "TOOL_FUNCTIONS",
]

