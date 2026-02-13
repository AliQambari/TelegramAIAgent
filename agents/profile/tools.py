"""Profile/account tools."""

from services.telegram.messaging_api import (
    get_me,
    get_privacy_settings,
    get_user_photos,
    get_user_status,
    set_privacy_settings,
    update_profile,
)

TOOL_FUNCTIONS = {
    "get_me": get_me,
    "update_profile": update_profile,
    "get_user_photos": get_user_photos,
    "get_user_status": get_user_status,
    "get_privacy_settings": get_privacy_settings,
    "set_privacy_settings": set_privacy_settings,
}

__all__ = [
    "get_me",
    "update_profile",
    "get_user_photos",
    "get_user_status",
    "get_privacy_settings",
    "set_privacy_settings",
    "TOOL_FUNCTIONS",
]

