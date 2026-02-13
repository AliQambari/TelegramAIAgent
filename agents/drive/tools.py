"""Google Drive tools."""

from services.drive import google_drive_service
from services.drive.google_drive_service import (
    cleanup_temp_files,
    delete_drive_folder,
    delete_from_drive,
    download_from_drive,
    list_drive_files,
    list_drive_folders,
    upload_to_drive,
)


def set_drive_client(telegram_client) -> None:
    """Attach Telegram client used by Drive operations."""
    google_drive_service.client = telegram_client


TOOL_FUNCTIONS = {
    "upload_to_drive": upload_to_drive,
    "download_from_drive": download_from_drive,
    "list_drive_files": list_drive_files,
    "list_drive_folders": list_drive_folders,
    "delete_from_drive": delete_from_drive,
    "delete_drive_folder": delete_drive_folder,
    "cleanup_temp_files": cleanup_temp_files,
}

__all__ = [
    "set_drive_client",
    "upload_to_drive",
    "download_from_drive",
    "list_drive_files",
    "list_drive_folders",
    "delete_from_drive",
    "delete_drive_folder",
    "cleanup_temp_files",
    "TOOL_FUNCTIONS",
]
