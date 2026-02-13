# Agent Layer Guide

`agents/` contains domain packages only. Each domain owns its tools and schemas.

## Domain Package Contract

For every domain:

- `agents/<domain>/tools.py`: async tool implementations + `TOOL_FUNCTIONS`
- `agents/<domain>/schemas.py`: OpenAI tool schema list
- `agents/<domain>/__init__.py`: exports for registry composition

## Current Domains

- Core messaging and identity: `messages`, `groups`, `contacts`, `profile`
- Knowledge and utilities: `memory`, `internet`, `utility`, `code`, `persian`
- Automation and execution: `schedule`, `workflow`, `meeting`, `executor`
- Content and files: `files`, `documents`, `drive`
- Runtime diagnostics: `observability`

## Cross-Layer Boundaries

- `core/`: routing, schema composition, function registry, architecture validation
- `services/`: Telegram/Drive/Persian/channel backend adapters
- `infrastructure/`: persistence, scheduler runtime, context, text normalization
- `app/`: runtime container and command handlers

## Add a Tool

1. Implement in `agents/<domain>/tools.py`.
2. Register in `TOOL_FUNCTIONS` in same module.
3. Add matching schema in `agents/<domain>/schemas.py`.
4. If tool should be routed by `/ai`, add it to the domain list in `core/router.py`.
5. Validate with `python -m core.validate_architecture`.

## Quality Guards

- Duplicate tool names across domains are blocked.
- Schema/function mismatch is blocked.
- Domain ownership drift is blocked.
- Unknown router/core tool references are blocked.
