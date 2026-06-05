"""Create DOCX/PDF exports from Telegram messages."""

from __future__ import annotations

import os
import re
import tempfile
from html import escape
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class ExportMessage:
    message_id: int
    sender: str
    date: str
    text: str


def sanitize_export_filename(value: str, extension: str) -> str:
    """Return a safe filename with the requested extension."""
    stem = re.sub(r"[^\w\-. ]+", "_", (value or "").strip(), flags=re.UNICODE)
    stem = re.sub(r"\s+", "_", stem).strip("._") or "telegram_export"
    stem = re.sub(r"_+", "_", stem)
    ext = extension.lstrip(".")
    if not stem.lower().endswith(f".{ext.lower()}"):
        stem = f"{stem}.{ext}"
    return stem


def _message_text(message) -> str:
    text = (getattr(message, "message", None) or getattr(message, "raw_text", None) or "").strip()
    return text or "[Media/No text]"


def _sender_name(message) -> str:
    sender = getattr(message, "sender", None)
    if sender:
        first = getattr(sender, "first_name", "") or ""
        last = getattr(sender, "last_name", "") or ""
        username = getattr(sender, "username", "") or ""
        name = f"{first} {last}".strip()
        if username:
            return f"{name} (@{username})" if name else f"@{username}"
        if name:
            return name
    sender_id = getattr(message, "sender_id", None)
    return str(sender_id or "Unknown")


def normalize_messages(messages: Iterable[object]) -> List[ExportMessage]:
    """Convert Telethon messages into stable export records."""
    records: List[ExportMessage] = []
    for message in messages:
        date_value = getattr(message, "date", None)
        if isinstance(date_value, datetime):
            date_text = date_value.strftime("%Y-%m-%d %H:%M")
        else:
            date_text = str(date_value or "")
        records.append(
            ExportMessage(
                message_id=int(getattr(message, "id", 0) or 0),
                sender=_sender_name(message),
                date=date_text,
                text=_message_text(message),
            )
        )
    return records


def _export_path(title: str, extension: str) -> str:
    filename = sanitize_export_filename(title, extension)
    return os.path.join(tempfile.gettempdir(), filename)


def create_docx_export(messages: Iterable[ExportMessage], title: str = "Telegram Export") -> str:
    """Create a DOCX file and return its path."""
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError(
            "DOCX export needs python-docx installed in the bot runtime. "
            "Install it with: python -m pip install python-docx"
        ) from exc

    records = list(messages)
    path = _export_path(title, "docx")

    document = Document()
    document.add_heading(title, level=1)
    document.add_paragraph(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    document.add_paragraph(f"Messages: {len(records)}")

    for item in records:
        document.add_heading(f"Message {item.message_id}", level=2)
        meta = document.add_paragraph()
        meta.add_run("Sender: ").bold = True
        meta.add_run(item.sender)
        meta.add_run(" | Date: ").bold = True
        meta.add_run(item.date)
        document.add_paragraph(item.text)

    document.save(path)
    return path


def create_pdf_export(messages: Iterable[ExportMessage], title: str = "Telegram Export") -> str:
    """Create a PDF file and return its path."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    records = list(messages)
    path = _export_path(title, "pdf")
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
        Paragraph(f"Messages: {len(records)}", styles["Normal"]),
        Spacer(1, 12),
    ]

    for item in records:
        story.append(Paragraph(f"Message {item.message_id}", styles["Heading2"]))
        story.append(
            Paragraph(
                f"<b>Sender:</b> {escape(item.sender)} | <b>Date:</b> {escape(item.date)}",
                styles["Normal"],
            )
        )
        for paragraph in item.text.splitlines() or [item.text]:
            story.append(Paragraph(escape(paragraph), styles["BodyText"]))
        story.append(Spacer(1, 10))

    doc = SimpleDocTemplate(path, pagesize=A4)
    doc.build(story)
    return path


def remove_export_file(path: Optional[str]) -> None:
    if not path:
        return
    try:
        if os.path.exists(path):
            os.remove(path)
    except Exception:
        pass
