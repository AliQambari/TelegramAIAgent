"""Architecture validation entrypoint for CI and local checks."""

from core.function_registry import (
    FUNCTION_MAP,
    TOOL_GROUPS,
    assert_agent_config,
    assert_core_tools,
    assert_group_alignment,
    assert_tool_schemas,
)
from core.tool_schemas import TOOLS, TOOL_SCHEMA_GROUPS
from core.router import AGENTS, CORE_TOOLS


def run_all_validations() -> None:
    """Run all registry/schema/routing validations."""
    assert_tool_schemas(TOOLS, FUNCTION_MAP)
    assert_group_alignment(TOOL_SCHEMA_GROUPS, TOOL_GROUPS)
    assert_agent_config(AGENTS, FUNCTION_MAP)
    assert_core_tools(CORE_TOOLS, FUNCTION_MAP)


def main() -> None:
    """CLI entrypoint."""
    run_all_validations()
    print("architecture_validation_ok")


if __name__ == "__main__":
    main()
