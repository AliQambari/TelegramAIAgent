# Extending the Bot

This codebase is structured to keep tools modular, validated, and easy to evolve.

## Architecture Contract

For each domain (agent):

- `agents/<domain>/tools.py`: async implementations and `TOOL_FUNCTIONS`
- `agents/<domain>/schemas.py`: OpenAI tool schemas
- `agents/<domain>/__init__.py`: exports

Cross-domain composition:

- `core/tool_schemas.py`: composes `TOOLS` and `TOOL_SCHEMA_GROUPS`
- `core/function_registry.py`: composes `FUNCTION_MAP` and `TOOL_GROUPS`
- `core/router.py`: routing map (`AGENTS`, `CORE_TOOLS`, prompts)
- `core/validate_architecture.py`: validation entrypoint

Runtime wiring:

- `app/runtime.py`: mutable runtime state and tool-call wrapper
- `app/handlers/*.py`: command handlers (`/ai`, `/fwd`, `/ud`, system, media)
- `main.py`: thin bootstrap only

## Add a New Tool (Existing Domain)

1. Implement the async function in `agents/<domain>/tools.py`.
2. Register it in `<domain>.TOOL_FUNCTIONS`.
3. Add schema in `agents/<domain>/schemas.py`.
4. Export from `agents/<domain>/__init__.py` if needed.
5. If the tool should be routable via `/ai`, add its name under the correct agent in `core/router.py`.
6. Run validation and tests.

## Add a New Domain (New Agent)

1. Create `agents/<new_domain>/tools.py`, `schemas.py`, `__init__.py`.
2. Add imports and group entries in:
   - `core/tool_schemas.py`
   - `core/function_registry.py`
3. Add agent config entry in `core/router.py` (tools + system prompt).
4. Run architecture validation.

## Add a New Top-Level Command

If you want a command outside `/ai` (for example `/xyz`):

1. Add handler module under `app/handlers/` (or extend an existing one).
2. Register it through `app/handlers/__init__.py` and `main.py` registration path.
3. Keep command-specific parsing deterministic first, with optional LLM fallback.

## Validation Rules (Fail Fast)

Validation blocks startup/CI if any of these fail:

- Duplicate tool schemas
- Schema without implementation
- Implementation without schema in its declared domain
- Router references unknown tool names
- Core tool references unknown tool names

## Commands

```powershell
python -m core.validate_architecture
python -m pytest -q test_router.py test_context_runtime.py test_validation.py test_architecture_validation.py
python -m py_compile main.py app\runtime.py app\handlers\*.py core\*.py agents\*\*.py services\*\*.py infrastructure\*\*.py
```

## Best Practices

- One owner per tool: one domain, one implementation, one schema.
- Keep provider APIs in `services/`, not inside domain logic.
- Keep scheduler/db/context in `infrastructure/`.
- Keep routing and registries in `core/`.
- Keep `main.py` thin and avoid business logic there.
- Prefer deterministic parsers for slash commands, with constrained LLM fallback.
- Add tests for parser behavior and edge-case routing before release.
