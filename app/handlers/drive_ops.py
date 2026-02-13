"""Drive command handlers (/ud)."""

from telethon import events

from agents.drive.tools import (
    delete_drive_folder,
    delete_from_drive,
    download_from_drive,
    list_drive_files,
    list_drive_folders,
    upload_to_drive,
)
from app.runtime import AppRuntime
from core.command_helpers import (
    _canonicalize_ud_command,
    _parse_ud_filename_and_folder,
    _parse_ud_request_deterministic,
    _sanitize_ud_llm_output,
)
from infrastructure.text.encoding import normalize_user_text


def register_drive_handlers(runtime: AppRuntime) -> None:
    """Register /ud command handlers."""
    client = runtime.client

    async def generate_ud_command(user_request: str):
        system_prompt = """You convert user text into EXACTLY one drive command.

Allowed outputs only:
- !listfolders
- !listfiles [folder]
- !upload [folder]
- !download <filename> [folder]
- !delete <filename> [folder]
- !deletefolder <foldername>
- INVALID

Hard rules:
1) Output one line only. No markdown, no explanation.
2) If intent is unclear or required fields are missing, output INVALID.
3) Keep filenames as-is (including spaces/parentheses) without quotes.
4) Use !deletefolder only for folders.
5) Use !delete only for files.
6) If folder is unknown/omitted, keep it optional.

Examples:
User: list folders
Output: !listfolders

User: list files in Photos
Output: !listfiles Photos

User: upload this to Photos
Output: !upload Photos

User: upload this
Output: !upload

User: download report.pdf
Output: !download report.pdf

User: download report.pdf from Documents
Output: !download report.pdf from Documents

User: delete old_file.txt from Documents
Output: !delete old_file.txt from Documents

User: remove Photos folder
Output: !deletefolder Photos

User: delete folder Photos
Output: !deletefolder Photos
"""

        try:
            response = runtime.openai_client.chat.completions.create(
                model=runtime.current_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_request},
                ],
                max_tokens=80,
                temperature=0,
            )
            raw = response.choices[0].message.content or ""
            return _sanitize_ud_llm_output(raw)
        except Exception as e:
            print(f"Error generating command: {e}")
            return None

    async def execute_ud_command(event, command_str: str, chat_id: int) -> str:
        normalized = _canonicalize_ud_command(command_str)
        if not normalized:
            return "[error] Could not parse drive command."

        parts = normalized.strip().split(maxsplit=1)
        if not parts:
            return "[error] Empty drive command."

        cmd = parts[0].lower()
        rest = parts[1] if len(parts) > 1 else ""

        if cmd == "!listfolders":
            return await list_drive_folders()
        if cmd == "!listfiles":
            folder = rest.strip() if rest else None
            return await list_drive_files(folder)
        if cmd == "!upload":
            if not event.reply_to:
                return "[error] Reply to a message with media to upload"

            folder = rest.strip() if rest else None
            msg = await event.get_reply_message()
            if not msg or not msg.media:
                return "[error] No media in replied message"
            return await upload_to_drive(message_id=msg.id, chat_id=chat_id, folder=folder)
        if cmd == "!download":
            if not rest:
                return "[error] Specify filename"

            filename, folder = _parse_ud_filename_and_folder(rest)
            if not filename:
                return "[error] Specify filename"
            return await download_from_drive(filename, folder, chat_id)
        if cmd == "!delete":
            if not rest:
                return "[error] Specify filename"

            filename, folder = _parse_ud_filename_and_folder(rest)
            if not filename:
                return "[error] Specify filename"
            return await delete_from_drive(filename, folder)
        if cmd == "!deletefolder":
            if not rest:
                return "[error] Specify folder name"
            return await delete_drive_folder(rest.strip())

        return "[error] Unsupported drive action."

    @client.on(events.NewMessage(pattern=r"^[/.]ud (.+)$", outgoing=True))
    async def handle_ud_command(event):
        user_request = event.pattern_match.group(1).strip()

        async with client.action(event.chat_id, "typing"):
            try:
                processing = await event.reply("[working] Processing...")
                llm_calls = 0
                route_used = "deterministic"

                command_str = _parse_ud_request_deterministic(user_request)
                if not command_str:
                    if not runtime.current_model:
                        await processing.edit(
                            "[error] Could not parse request deterministically.\n"
                            "Set a model for LLM fallback:\n"
                            "`/openrouter <model>` or `/groq <model>` or `/mistral <model>`"
                        )
                        return
                    route_used = "llm_fallback"
                    llm_calls = 1
                    llm_command = await generate_ud_command(user_request)
                    if (llm_command or "").strip().upper().startswith("INVALID"):
                        await processing.edit(
                            "[error] Drive request is ambiguous.\n"
                            "Try one of:\n"
                            "`/ud list folders`\n"
                            "`/ud list files in Photos`\n"
                            "`/ud upload this to Photos` (reply to media)"
                        )
                        return
                    command_str = _canonicalize_ud_command(llm_command or "")

                if not command_str:
                    await processing.edit(
                        "[error] Could not understand drive request.\n"
                        "Try examples:\n"
                        "`/ud list folders`\n"
                        "`/ud list files in Photos`\n"
                        "`/ud upload this to Photos` (reply to media)"
                    )
                    return

                await processing.edit("[working] Executing drive action...")
                result = await execute_ud_command(event, command_str, event.chat_id)
                result = normalize_user_text(result)
                if not result:
                    result = "[error] Could not execute drive action."

                shown_command = command_str if len(command_str) <= 120 else command_str[:117] + "..."
                await processing.edit(
                    f"{result}\n\n(diag: route={route_used} llm={llm_calls} run={shown_command})"
                )
            except Exception as e:
                await event.reply(f"[error] {str(e)}")

