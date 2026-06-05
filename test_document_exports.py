import os
from datetime import datetime

from app.handlers.document_export_ops import parse_export_request
from services.documents.export_service import (
    ExportMessage,
    create_docx_export,
    create_pdf_export,
    remove_export_file,
    sanitize_export_filename,
)


def test_parse_export_reply_defaults():
    fmt, limit, use_reply_only, title = parse_export_request("docx", "")
    assert fmt == "docx"
    assert limit == 1
    assert use_reply_only is True
    assert title == "Telegram Export"


def test_parse_export_last_messages_pdf():
    fmt, limit, use_reply_only, title = parse_export_request("export", "pdf last 25 title Notes")
    assert fmt == "pdf"
    assert limit == 25
    assert use_reply_only is False
    assert title == "Notes"


def test_sanitize_export_filename():
    assert sanitize_export_filename("Meeting: Notes?", "pdf") == "Meeting_Notes.pdf"


def test_create_docx_and_pdf_exports():
    messages = [
        ExportMessage(
            message_id=1,
            sender="Alice",
            date=datetime(2026, 6, 5, 12, 0).strftime("%Y-%m-%d %H:%M"),
            text="Hello from Telegram",
        )
    ]

    docx_path = create_docx_export(messages, "Test Export")
    pdf_path = create_pdf_export(messages, "Test Export")
    try:
        assert os.path.exists(docx_path)
        assert os.path.getsize(docx_path) > 0
        assert os.path.exists(pdf_path)
        assert os.path.getsize(pdf_path) > 0
    finally:
        remove_export_file(docx_path)
        remove_export_file(pdf_path)

