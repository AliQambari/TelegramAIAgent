"""OpenAI tool schemas for the documents domain."""

from typing import Any, Dict, List

DOCUMENTS_TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_chat_digest",
            "description": (
                "Create a structured briefing digest from recent messages in a chat."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "limit": {"type": "integer"},
                    "language": {"type": "string"},
                },
                "required": ["chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_decisions_from_chat",
            "description": (
                "Extract explicit decisions/commitments from chat history with message references."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "limit": {"type": "integer"},
                    "language": {"type": "string"},
                },
                "required": ["chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_chat_digest_file",
            "description": (
                "Generate a digest from source chat and send it as a file to destination chat."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "destination_chat_id": {"type": ["integer", "string"]},
                    "limit": {"type": "integer"},
                    "language": {"type": "string"},
                    "filename": {"type": "string"},
                },
                "required": ["chat_id", "destination_chat_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_text_from_media",
            "description": (
                "Extract text from a media message (image or PDF). "
                "Uses direct PDF text extraction first, then Mistral OCR with Groq fallback."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": ["integer", "string"]},
                    "message_id": {"type": "integer"},
                    "language_hint": {
                        "type": "string",
                        "description": "Language hint for OCR, e.g. auto, fa, en.",
                    },
                    "max_pages": {
                        "type": "integer",
                        "description": "Maximum PDF pages for extraction/OCR (default 5).",
                    },
                    "force_vision": {
                        "type": "boolean",
                        "description": "Skip direct PDF extraction and force vision OCR.",
                    },
                    "send_as_file": {
                        "type": "boolean",
                        "description": "Send OCR output as a text file instead of chat text.",
                    },
                    "destination_chat_id": {"type": ["integer", "string"]},
                    "output_filename": {"type": "string"},
                },
                "required": ["chat_id", "message_id"],
            },
        },
    },
]

__all__ = ["DOCUMENTS_TOOL_SCHEMAS"]
