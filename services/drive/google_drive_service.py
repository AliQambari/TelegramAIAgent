"""Google Drive operations used by Drive agent tools."""

import gc
import os
import shutil
import tempfile
import time
from typing import List, Optional

try:
    from pydrive2.auth import GoogleAuth
    from pydrive2.drive import GoogleDrive

    DRIVE_IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover
    GoogleAuth = None  # type: ignore[assignment]
    GoogleDrive = None  # type: ignore[assignment]
    DRIVE_IMPORT_ERROR = exc

# Global Drive instance and Telegram client bindings.
drive = None
client = None
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _dependency_error_message() -> str:
    if DRIVE_IMPORT_ERROR is None:
        return ""
    return f"[error] Google Drive dependency unavailable (PyDrive2): {DRIVE_IMPORT_ERROR}"


def _ensure_drive_ready():
    if DRIVE_IMPORT_ERROR is not None:
        raise RuntimeError(_dependency_error_message())
    if client is None:
        raise RuntimeError("[error] Telegram client is not initialized for Drive operations.")
    return init_drive()


def _safe_unlink(path: str, retries: int = 4, delay_seconds: float = 0.35) -> bool:
    """Best-effort local file cleanup without shell commands."""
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


def _escape_query_literal(value: str) -> str:
    return (value or "").replace("'", "\\'")


def init_drive():
    """Initialize Google Drive connection using settings.yaml."""
    global drive
    if DRIVE_IMPORT_ERROR is not None:
        raise RuntimeError(_dependency_error_message())
    if drive:
        return drive

    settings_path = os.path.join(PROJECT_ROOT, "settings.yaml")
    gauth = GoogleAuth(settings_file=settings_path)

    try:
        gauth.LoadCredentials()
    except Exception:
        pass

    if gauth.credentials is None:
        gauth.CommandLineAuth()
    elif gauth.access_token_expired:
        gauth.Refresh()
    else:
        gauth.Authorize()

    try:
        gauth.SaveCredentials()
    except Exception:
        pass

    drive = GoogleDrive(gauth)
    return drive


def _get_folder(folder_name: str, parent_id: str = "root") -> Optional[str]:
    """Get folder ID if it exists under parent, otherwise None."""
    query = (
        f"title='{_escape_query_literal(folder_name)}' and '{parent_id}' in parents "
        "and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    file_list = drive.ListFile({"q": query}).GetList()
    return file_list[0]["id"] if file_list else None


def _get_or_create_folder(folder_name: str, parent_id: str = "root") -> str:
    """Get folder ID or create folder when missing."""
    folder_id = _get_folder(folder_name, parent_id)
    if folder_id:
        return folder_id

    folder = drive.CreateFile(
        {
            "title": folder_name,
            "parents": [{"id": parent_id}],
            "mimeType": "application/vnd.google-apps.folder",
        }
    )
    folder.Upload()
    return folder["id"]


async def upload_to_drive(message_id, chat_id, folder=None):
    """Upload file from Telegram message to Google Drive."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    msg = await client.get_messages(chat_id, ids=message_id)
    if not msg or not msg.media:
        return "[error] No media found in replied message."

    temp_dir = os.path.join(PROJECT_ROOT, "gdrive_temp")
    os.makedirs(temp_dir, exist_ok=True)
    file_path = await client.download_media(msg, file=temp_dir)
    if not file_path or not os.path.exists(file_path):
        return "[error] Failed to download media from Telegram."

    filename = os.path.basename(file_path)
    parent_folder = _get_or_create_folder("Telegram")

    if folder:
        target_folder = _get_or_create_folder(folder, parent_id=parent_folder)
        path_display = f"Telegram/{folder}/"
    else:
        target_folder = parent_folder
        path_display = "Telegram/"

    size_mb = os.path.getsize(file_path) / (1024 * 1024)

    upload_file = drive.CreateFile({"title": filename, "parents": [{"id": target_folder}]})
    upload_file.SetContentFile(file_path)
    upload_file.Upload()

    cleanup_ok = _safe_unlink(file_path)
    cleanup_note = "" if cleanup_ok else " (local temp cleanup skipped)"
    return f"[ok] Uploaded to {path_display}{filename} ({size_mb:.2f} MB){cleanup_note}"


async def download_from_drive(filename, folder=None, chat_id=None):
    """Download file from Google Drive and optionally send to Telegram."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    parent_folder = _get_folder("Telegram")
    if not parent_folder:
        return "[error] Telegram/ folder does not exist."

    if folder:
        target_folder = _get_folder(folder, parent_id=parent_folder)
        if not target_folder:
            return f"[error] Telegram/{folder}/ does not exist."
    else:
        target_folder = parent_folder

    query = (
        f"title='{_escape_query_literal(filename)}' and '{target_folder}' in parents and trashed=false"
    )
    file_list = drive.ListFile({"q": query}).GetList()
    if not file_list:
        return f"[error] File not found: {filename}"

    file_obj = file_list[0]
    temp_path = os.path.join(tempfile.gettempdir(), filename)
    file_obj.GetContentFile(temp_path)

    if chat_id:
        await client.send_file(chat_id, temp_path)
        _safe_unlink(temp_path)
        return f"[ok] Sent {filename} to chat."

    return f"[ok] Downloaded {filename}."


async def list_drive_files(folder=None):
    """List files in Google Drive folder."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    parent_folder = _get_folder("Telegram")
    if not parent_folder:
        return "[info] Telegram/ folder does not exist yet. Upload a file first."

    if folder:
        target_folder = _get_folder(folder, parent_id=parent_folder)
        if not target_folder:
            return f"[info] Telegram/{folder}/ does not exist."
        path_display = f"Telegram/{folder}/"
    else:
        target_folder = parent_folder
        path_display = "Telegram/"

    query = (
        f"'{target_folder}' in parents and "
        "mimeType!='application/vnd.google-apps.folder' and trashed=false"
    )
    file_list = drive.ListFile({"q": query}).GetList()

    if not file_list:
        return f"[info] {path_display} is empty."

    lines = [f"Files in {path_display} ({len(file_list)}):", ""]
    for item in file_list:
        size_mb = int(item.get("fileSize", 0)) / (1024 * 1024) if item.get("fileSize") else 0
        lines.append(f"- {item['title']} ({size_mb:.2f} MB)")
    return "\n".join(lines)


async def list_drive_folders():
    """List all subfolders in Telegram/ parent folder."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    parent_folder = _get_folder("Telegram")
    if not parent_folder:
        return "[info] Telegram/ folder does not exist yet. Upload a file first."

    query = (
        f"'{parent_folder}' in parents and "
        "mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    folder_list = drive.ListFile({"q": query}).GetList()

    if not folder_list:
        return "[info] No subfolders in Telegram/."

    lines = [f"Folders in Telegram/ ({len(folder_list)}):", ""]
    for folder_obj in folder_list:
        file_query = (
            f"'{folder_obj['id']}' in parents and "
            "mimeType!='application/vnd.google-apps.folder' and trashed=false"
        )
        files = drive.ListFile({"q": file_query}).GetList()
        lines.append(f"- {folder_obj['title']}/ ({len(files)} files)")

    return "\n".join(lines)


async def delete_from_drive(filename, folder=None):
    """Delete file from Google Drive."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    parent_folder = _get_folder("Telegram")
    if not parent_folder:
        return "[error] Telegram/ folder does not exist."

    if folder:
        target_folder = _get_folder(folder, parent_id=parent_folder)
        if not target_folder:
            return f"[error] Telegram/{folder}/ does not exist."
    else:
        target_folder = parent_folder

    if not target_folder or not isinstance(target_folder, str):
        return f"[error] Invalid folder ID: {target_folder}"

    safe_filename = _escape_query_literal(filename)
    query = f"title='{safe_filename}' and '{target_folder}' in parents and trashed=false"

    try:
        file_list = drive.ListFile({"q": query}).GetList()
    except Exception:
        file_list = []

    if not file_list:
        contains_query = f"title contains '{safe_filename}' and '{target_folder}' in parents and trashed=false"
        try:
            file_list = drive.ListFile({"q": contains_query}).GetList()
        except Exception:
            file_list = []

    if not file_list:
        return f"[error] File not found: {filename}"

    file_obj = file_list[0]
    if file_obj.get("mimeType") == "application/vnd.google-apps.folder":
        return f"[error] Cannot delete folder '{filename}'. Use folder delete command."

    file_obj.Delete()
    return f"[ok] Deleted file: {filename}"


async def delete_drive_folder(folder_name):
    """Delete subfolder from Google Drive Telegram/ parent."""
    try:
        _ensure_drive_ready()
    except Exception as e:
        return str(e)

    parent_folder = _get_folder("Telegram")
    if not parent_folder:
        return "[error] Telegram/ folder does not exist."

    query = (
        f"'{parent_folder}' in parents and "
        "mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    all_folders: List[dict] = drive.ListFile({"q": query}).GetList()
    if not all_folders:
        return "[error] No subfolders found in Telegram/."

    target = None
    wanted = (folder_name or "").rstrip("/").strip()
    for folder_obj in all_folders:
        if folder_obj["title"].rstrip("/") == wanted:
            target = folder_obj
            break

    if not target:
        available = ", ".join(f"'{f['title']}'" for f in all_folders)
        return f"[error] Folder '{folder_name}' not found. Available: {available}"

    target.Delete()
    return f"[ok] Deleted folder: {target['title']}"


async def cleanup_temp_files():
    """Clean temporary Drive upload/download files."""
    temp_dir = os.path.join(PROJECT_ROOT, "gdrive_temp")

    if not os.path.exists(temp_dir):
        return "[ok] Temp folder already clean."

    try:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return "[ok] Cleaned up temp files."
    except Exception as e:
        return f"[warn] Cleanup failed: {str(e)}"
