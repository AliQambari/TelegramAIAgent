# Telegram AI Agent

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](#quick-start)
[![Telethon](https://img.shields.io/badge/Telegram-Telethon-2CA5E0.svg)](https://github.com/LonamiWebs/Telethon)
[![License](https://img.shields.io/badge/License-Apache--2.0-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Stable%20Release-brightgreen.svg)](#stable-release-baseline)
[![Tests](https://img.shields.io/badge/Tests-Pytest-informational.svg)](#validation-and-tests)

Production-ready Telegram assistant running on your own account, with modular multi-agent routing and tool-backed execution.

Core runtime: Python + Telethon.

## Who This Is For

- Power users who want Telegram as an AI operations console
- Builders who need a modular, domain-agent architecture they can extend
- Teams that want practical automation without losing tool-level control

## Stable Release Baseline

This repo is now organized for long-term maintenance:

- 17 domain agents with per-domain `tools.py` and `schemas.py`
- Central schema composition in `core/tool_schemas.py`
- Central function registry and validation in `core/function_registry.py`
- Runtime orchestration split into `app/runtime.py` and `app/handlers/*`
- Fast deterministic command paths for `/fwd` and `/ud`
- Guarded `/ai` flow with tool-forced fallback and disambiguation

## Project Structure

```text
.
|-- main.py
|-- app/
|   |-- runtime.py
|   `-- handlers/
|       |-- ai.py
|       |-- system.py
|       |-- forwarding.py
|       |-- drive_ops.py
|       |-- media_ops.py
|       `-- ops.py
|-- agents/
|   `-- <domain>/
|       |-- tools.py
|       |-- schemas.py
|       `-- __init__.py
|-- core/
|   |-- router.py
|   |-- tool_schemas.py
|   |-- function_registry.py
|   `-- validate_architecture.py
|-- services/
|   |-- telegram/
|   |-- drive/
|   |-- persian/
|   `-- channel_forwarding/
|-- infrastructure/
|   |-- context/
|   |-- persistence/
|   |-- scheduling/
|   `-- text/
`-- tests
```

## Quick Start

### 1. Install (Windows / PowerShell)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Install (Linux/macOS)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Generate Telegram Session

```bash
python generate_session.py
```

### 4. Configure `.env`

At least one provider key is required.

```env
TELEGRAM_API_ID=...
TELEGRAM_API_HASH=...
TELEGRAM_SESSION_STRING=...

OPENROUTER_API_KEY=...
# optional
GROQ_API_KEY=...
MISTRAL_API_KEY=...
```

### 5. Run

```bash
python main.py
```

## Docker / Northflank (Repo Deploy)

### Build and run locally

```bash
docker compose up --build -d
docker compose logs -f
```

Notes:
- `docker-compose.yml` mounts `/data` to keep sqlite state persistent.
- Add env vars in `.env` (same keys as local runtime).

### Deploy on Northflank from repository

1. Push this repo to GitHub.
2. In Northflank, create a `Combined Service` from your repository.
3. Build with `Dockerfile` (`/Dockerfile`, context `/`).
4. Add environment variables:
   - `TELEGRAM_API_ID`
   - `TELEGRAM_API_HASH`
   - `TELEGRAM_SESSION_STRING`
   - one provider key: `OPENROUTER_API_KEY` or `GROQ_API_KEY` or `MISTRAL_API_KEY`
5. Add a persistent volume mounted at `/data`.
6. Run with `1` instance.

## Model Commands

Set the active model/provider:

```text
/openrouter <model_id>
/groq <model_id>
/mistral <model_id>
/whichmodel
```

Example:

```text
/openrouter anthropic/claude-sonnet-4-20250514
/groq llama-3.3-70b-versatile
/mistral mistral-large-latest
```

## Runtime Commands

### Core

- `/ai <request>`: multi-agent orchestration with tool calling
- `/fwd <request>`: fast channel-forwarding command path
- `/ud <request>`: fast Google Drive command path
- If you want to use Google Drive features (`/ud`), see `DRIVE_SETUP.md` first.

### Media and Utility

- `/dl <url>`
- `/dl audio <url>`
- `/link` (reply to media)
- `/stt` (reply to voice)
- `/tts` (reply to text or inline text)
- `/vision` (reply to image)

### Diagnostics and Context

- `/health`
- `/ctx`
- `/clearctx`
- `/cheatsheet [topic]`
- `/help`

Cheatsheet topics: `commands`, `models`, `ai`, `diag`, `media`, `stt`, `tts`, `fwd`, `ud`, `documents`, `workflow`, `executor`, `meeting`, `observability`, `context`, `agents`.

## Example Workflows

### 1) Direct `/ai` multi-step action

```text
/ai Find Ali in my chats, send "I'm James", then pin that message.
```

Expected behavior:
- resolves target chat via contacts/messages tools
- sends message
- pins sent message
- returns result plus compact `[diag]`

### 2) Fast forwarding with `/fwd`

```text
/fwd From @source_channel forward 1 message containing "release notes" to @target_channel
```

Expected behavior:
- deterministic forwarding path (no heavy orchestration)
- explicit count/keyword handling
- concise success/failure summary

### 3) Drive operations with `/ud`

```text
/ud delete file "Quarterly_Report.pdf" from folder "Archive/2025"
```

Expected behavior:
- resolves path and file match
- executes one drive action
- returns compact result with minimal noise

## `/ai` Execution Strategy

`/ai` uses a staged fallback to reduce refusals and hallucinations:

1. Routed tools with `tool_choice=auto`
2. Routed tools with `tool_choice=required`
3. Expanded agent set with `tool_choice=required`
4. All tools with `tool_choice=required`
5. Direct guard execution for known intents (task cancel, chat list, contact list, OCR)

If multiple contact targets match, it pauses and asks for explicit selection before acting.

## Diagnostic Line

Each `/ai` answer ends with compact diagnostics:

```text
[diag] sel=<instant|fallback|manual> route=<agents> llm=<n> fn=<n> loaded=<base/peak> used=<tools> ...
```

Key fields:

- `sel`: selector type
- `route`: selected agents
- `llm`: LLM call count in the turn
- `fn`: tool/function calls executed
- `loaded`: base and peak tool counts exposed to the model
- `used`: actual called tools
- `rms` / `tms`: route time and total turn time in ms

## Agent Domains

- `memory`
- `internet`
- `messages`
- `groups`
- `contacts`
- `executor`
- `profile`
- `files`
- `documents`
- `drive`
- `schedule`
- `workflow`
- `meeting`
- `observability`
- `persian`
- `code`
- `utility`

## OCR and Document Extraction

`extract_text_from_media` pipeline:

1. PDF text layer extraction (`pypdf`) when available
2. Mistral OCR (`/v1/ocr`) for scanned PDFs and images
3. Groq vision OCR fallback if Mistral OCR fails

For PDF image rendering fallback, `PyMuPDF` is used.

## Validation and Tests

```bash
python -m core.validate_architecture
python -m pytest -q test_router.py test_context_runtime.py test_validation.py test_architecture_validation.py
```

Optional compile check:

```bash
python -m py_compile main.py app\runtime.py app\handlers\*.py core\*.py agents\*\*.py services\*\*.py infrastructure\*\*.py
```

## Related Docs

- `EXTENDING.md`: how to add tools and domains safely
- `CHANNEL_FORWARDING.md`: `/fwd` behavior and examples
- `DRIVE_SETUP.md`: Google Drive OAuth setup and `/ud` usage
- `agents/README.md`: agent layer conventions

## Security Notes

- Keep `TELEGRAM_SESSION_STRING` private.
- Keep `.env`, `client_secrets.json`, `credentials.json`, and `settings.yaml` out of git.
- Review tool capabilities before exposing this bot to shared environments.

## Limitations

- Depends on external APIs (OpenRouter, Groq, Mistral, Telegram); outages and rate limits affect behavior.
- OCR quality depends on source quality and provider output, especially for low-resolution scans.
- Telegram account automation can be rate-limited or restricted by Telegram policy in aggressive usage patterns.
- Multi-step actions are strong but still probabilistic with LLM planning; critical flows should keep guardrails enabled.

## License

Apache-2.0 (see `LICENSE`).
