"""Contact and chat-discovery tools."""

from services.telegram.messaging_api import (
    add_contact,
    block_user,
    delete_contact,
    get_blocked_users,
    get_chats,
    get_contact_chats,
    get_contact_ids,
    get_direct_chat_by_contact,
    get_last_interaction,
    list_contacts,
    list_chats,
    resolve_username,
    search_contacts,
    search_public_chats,
    unblock_user,
)

TOOL_FUNCTIONS = {
    "search_contacts": search_contacts,
    "add_contact": add_contact,
    "delete_contact": delete_contact,
    "block_user": block_user,
    "unblock_user": unblock_user,
    "get_blocked_users": get_blocked_users,
    "get_contact_ids": get_contact_ids,
    "get_direct_chat_by_contact": get_direct_chat_by_contact,
    "get_contact_chats": get_contact_chats,
    "get_last_interaction": get_last_interaction,
    "resolve_username": resolve_username,
    "search_public_chats": search_public_chats,
    "get_chats": get_chats,
    "list_chats": list_chats,
    "list_contacts": list_contacts,
}

__all__ = [
    "search_contacts",
    "add_contact",
    "delete_contact",
    "block_user",
    "unblock_user",
    "get_blocked_users",
    "get_contact_ids",
    "get_direct_chat_by_contact",
    "get_contact_chats",
    "get_last_interaction",
    "resolve_username",
    "search_public_chats",
    "get_chats",
    "list_chats",
    "list_contacts",
    "TOOL_FUNCTIONS",
]

