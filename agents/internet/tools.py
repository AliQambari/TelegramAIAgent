"""Internet-domain tools."""

from services.telegram.assistant_api import fetch_webpage, http_request, quick_search, search_and_send_images

TOOL_FUNCTIONS = {
    "quick_search": quick_search,
    "fetch_webpage": fetch_webpage,
    "http_request": http_request,
    "search_and_send_images": search_and_send_images,
}

__all__ = [
    "quick_search",
    "fetch_webpage",
    "http_request",
    "search_and_send_images",
    "TOOL_FUNCTIONS",
]

