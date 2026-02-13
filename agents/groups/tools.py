"""Group-management tools."""

from services.telegram.messaging_api import (
    demote_admin,
    edit_chat_title,
    get_admins,
    get_banned_users,
    get_invite_link,
    get_participants,
    join_chat_by_link,
    leave_chat,
    promote_admin,
    subscribe_public_channel,
)
from services.telegram.assistant_api import (
    ban_user,
    create_group,
    create_poll,
    get_chat_statistics,
    set_slow_mode,
    unban_user,
)

TOOL_FUNCTIONS = {
    "create_group": create_group,
    "create_poll": create_poll,
    "get_chat_statistics": get_chat_statistics,
    "ban_user": ban_user,
    "unban_user": unban_user,
    "set_slow_mode": set_slow_mode,
    "edit_chat_title": edit_chat_title,
    "leave_chat": leave_chat,
    "get_participants": get_participants,
    "get_admins": get_admins,
    "get_banned_users": get_banned_users,
    "promote_admin": promote_admin,
    "demote_admin": demote_admin,
    "get_invite_link": get_invite_link,
    "join_chat_by_link": join_chat_by_link,
    "subscribe_public_channel": subscribe_public_channel,
}

__all__ = [
    "create_group",
    "create_poll",
    "get_chat_statistics",
    "ban_user",
    "unban_user",
    "set_slow_mode",
    "edit_chat_title",
    "leave_chat",
    "get_participants",
    "get_admins",
    "get_banned_users",
    "promote_admin",
    "demote_admin",
    "get_invite_link",
    "join_chat_by_link",
    "subscribe_public_channel",
    "TOOL_FUNCTIONS",
]

