"""File and media tools."""

from services.telegram.messaging_api import get_media_info
from services.telegram.assistant_api import (
    bulk_forward_messages,
    download_and_send_media,
    export_chat_to_file,
    get_media_download_link,
    send_file,
)

TOOL_FUNCTIONS = {
    "send_file": send_file,
    "export_chat_to_file": export_chat_to_file,
    "bulk_forward_messages": bulk_forward_messages,
    "download_and_send_media": download_and_send_media,
    "get_media_info": get_media_info,
}

__all__ = [
    "send_file",
    "export_chat_to_file",
    "bulk_forward_messages",
    "download_and_send_media",
    "get_media_info",
    "get_media_download_link",
    "TOOL_FUNCTIONS",
]

