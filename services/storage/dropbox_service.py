"""Dropbox operations for Telegram media/files."""

from __future__ import annotations

import gc
import os
import tempfile
import time
from typing import Optional

import httpx


client = None
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DROPBOX_API_URL = "https://api.dropboxapi.com/2"
DROPBOX_CONTENT_URL = "https://content.dropboxapi.com/2"
ROOT_FOLDER = "/Telegram"


def _access_token() -> str:
    token = (os.getenv("DROPBOX_ACCESS_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("[error] Add DROPBOX_ACCESS_TOKEN to your .env file.")
    return token


def _ensure_ready() -> str:
    if client is None:
        raise RuntimeError("[error] Telegram client is not initialized for Dropbox operations.")
    return _access_token()


def _safe_unlink(path: str, retries: int = 4, delay_seconds: float = 0.35) -> bool:
    for _ in range(retries):
        try:
            if os.path.exists(path):
                os.chmod(path, 0o666)
                os.remove(path)
            return True
        except Exception:
            gc.collect()
            time.sleep(delay_seconds)
    return not os.path.exists(path)


def _normalize_folder(folder: Optional[str]) -> str:
    value = (folder or "").strip().strip("/\\")
    if not value:
        return ROOT_FOLDER
    parts = [part.strip() for part in value.replace("\\", "/").split("/") if part.strip()]
    return ROOT_FOLDER + "/" + "/".join(parts)


def _join_dropbox_path(folder: Optional[str], filename: str) -> str:
    safe_name = os.path.basename(filename or "").strip()
    if not safe_name:
        raise ValueError("filename is empty")
    return f"{_normalize_folder(folder)}/{safe_name}"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def _dropbox_post(endpoint: str, payload: dict, token: str) -> dict:
    async with httpx.AsyncClient(timeout=60) as hclient:
        response = await hclient.post(
            f"{DROPBOX_API_URL}/{endpoint}",
            headers={**_headers(token), "Content-Type": "application/json"},
            json=payload,
        )
    if response.status_code >= 400:
        raise RuntimeError(f"Dropbox API error {response.status_code}: {response.text[:500]}")
    return response.json() if response.content else {}


async def _ensure_folder(path: str, token: str) -> None:
    if path == ROOT_FOLDER:
        await _ensure_folder_created(ROOT_FOLDER, token)
        return

    current = ""
    for part in [p for p in path.strip("/").split("/") if p]:
        current += f"/{part}"
        await _ensure_folder_created(current, token)


async def _ensure_folder_created(path: str, token: str) -> None:
    try:
        await _dropbox_post("files/create_folder_v2", {"path": path, "autorename": False}, token)
    except RuntimeError as exc:
        if "path/conflict/folder" in str(exc) or "path/conflict" in str(exc):
            return
        raise


async def upload_to_dropbox(message_id, chat_id, folder=None):
    """Upload replied Telegram media to Dropbox."""
    try:
        token = _ensure_ready()
    except Exception as exc:
        return str(exc)

    msg = await client.get_messages(chat_id, ids=message_id)
    if not msg or not msg.media:
        return "[error] No media found in replied message."

    temp_dir = os.path.join(PROJECT_ROOT, "dropbox_temp")
    os.makedirs(temp_dir, exist_ok=True)
    file_path = await client.download_media(msg, file=temp_dir)
    if not file_path or not os.path.exists(file_path):
        return "[error] Failed to download media from Telegram."

    filename = os.path.basename(file_path)
    folder_path = _normalize_folder(folder)
    dropbox_path = _join_dropbox_path(folder, filename)
    size_mb = os.path.getsize(file_path) / (1024 * 1024)

    try:
        await _ensure_folder(folder_path, token)
        async with httpx.AsyncClient(timeout=300) as hclient:
            with open(file_path, "rb") as handle:
                response = await hclient.post(
                    f"{DROPBOX_CONTENT_URL}/files/upload",
                    headers={
                        **_headers(token),
                        "Content-Type": "application/octet-stream",
                        "Dropbox-API-Arg": (
                            f'{{"path": "{dropbox_path}", "mode": "overwrite", '
                            '"autorename": false, "mute": false}}'
                        ),
                    },
                    content=handle.read(),
                )
        if response.status_code >= 400:
            return f"[error] Dropbox upload failed {response.status_code}: {response.text[:500]}"
    finally:
        cleanup_ok = _safe_unlink(file_path)

    cleanup_note = "" if cleanup_ok else " (local temp cleanup skipped)"
    return f"[ok] Uploaded to Dropbox {dropbox_path} ({size_mb:.2f} MB){cleanup_note}"


async def list_dropbox_files(folder=None):
    """List files in Dropbox /Telegram or a subfolder."""
    try:
        token = _access_token()
        folder_path = _normalize_folder(folder)
        payload = {"path": folder_path, "recursive": False, "include_deleted": False}
        data = await _dropbox_post("files/list_folder", payload, token)
    except RuntimeError as exc:
        text = str(exc)
        if "path/not_found" in text:
            return f"[info] Dropbox {folder_path if 'folder_path' in locals() else ROOT_FOLDER}/ does not exist."
        return text

    entries = data.get("entries", [])
    files = [entry for entry in entries if entry.get(".tag") == "file"]
    if not files:
        return f"[info] Dropbox {folder_path}/ has no files."

    lines = [f"Dropbox files in {folder_path}/ ({len(files)}):", ""]
    for item in files:
        size_mb = int(item.get("size") or 0) / (1024 * 1024)
        lines.append(f"- {item.get('name')} ({size_mb:.2f} MB)")
    return "\n".join(lines)


async def list_dropbox_folders():
    """List folders under Dropbox /Telegram."""
    try:
        token = _access_token()
        await _ensure_folder(ROOT_FOLDER, token)
        data = await _dropbox_post(
            "files/list_folder",
            {"path": ROOT_FOLDER, "recursive": False, "include_deleted": False},
            token,
        )
    except RuntimeError as exc:
        return str(exc)

    folders = [entry for entry in data.get("entries", []) if entry.get(".tag") == "folder"]
    if not folders:
        return "[info] No subfolders in Dropbox /Telegram/."

    lines = [f"Dropbox folders in {ROOT_FOLDER}/ ({len(folders)}):", ""]
    for item in folders:
        lines.append(f"- {item.get('name')}/")
    return "\n".join(lines)


async def download_from_dropbox(filename, folder=None, chat_id=None):
    """Download a Dropbox file and optionally send it to Telegram."""
    try:
        token = _ensure_ready()
        dropbox_path = _join_dropbox_path(folder, filename)
    except Exception as exc:
        return str(exc)

    temp_path = os.path.join(tempfile.gettempdir(), os.path.basename(filename))
    async with httpx.AsyncClient(timeout=300) as hclient:
        response = await hclient.post(
            f"{DROPBOX_CONTENT_URL}/files/download",
            headers={
                **_headers(token),
                "Dropbox-API-Arg": f'{{"path": "{dropbox_path}"}}',
            },
        )
    if response.status_code >= 400:
        return f"[error] Dropbox file not found or download failed: {filename}"

    with open(temp_path, "wb") as handle:
        handle.write(response.content)

    if chat_id:
        await client.send_file(chat_id, temp_path)
        _safe_unlink(temp_path)
        return f"[ok] Sent Dropbox file {filename} to chat."

    return f"[ok] Downloaded Dropbox file {filename}."


async def delete_from_dropbox(filename, folder=None):
    """Delete a file from Dropbox."""
    try:
        token = _access_token()
        dropbox_path = _join_dropbox_path(folder, filename)
        await _dropbox_post("files/delete_v2", {"path": dropbox_path}, token)
    except RuntimeError as exc:
        if "path_lookup/not_found" in str(exc):
            return f"[error] Dropbox file not found: {filename}"
        return str(exc)
    except Exception as exc:
        return f"[error] {exc}"

    return f"[ok] Deleted Dropbox file: {dropbox_path}"


async def delete_dropbox_folder(folder_name):
    """Delete a folder under Dropbox /Telegram."""
    wanted = (folder_name or "").strip().strip("/\\")
    if not wanted:
        return "[error] Specify folder name."
    try:
        token = _access_token()
        path = _normalize_folder(wanted)
        await _dropbox_post("files/delete_v2", {"path": path}, token)
    except RuntimeError as exc:
        if "path_lookup/not_found" in str(exc):
            return f"[error] Dropbox folder not found: {wanted}"
        return str(exc)

    return f"[ok] Deleted Dropbox folder: {path}"

