"""Aggregate registration for operational handlers."""

from app.runtime import AppRuntime

from .anonymous_ops import register_anonymous_handlers
from .dropbox_ops import register_dropbox_handlers
from .drive_ops import register_drive_handlers
from .document_export_ops import register_document_export_handlers
from .forwarding import register_forwarding_handlers
from .media_ops import register_media_handlers
from .qa_ops import register_qa_handlers
from .reminders import register_reminder_handlers


def register_ops_handlers(runtime: AppRuntime) -> None:
    """Register all operational command families."""
    register_anonymous_handlers(runtime)
    register_forwarding_handlers(runtime)
    register_drive_handlers(runtime)
    register_dropbox_handlers(runtime)
    register_document_export_handlers(runtime)
    register_media_handlers(runtime)
    register_qa_handlers(runtime)
    register_reminder_handlers(runtime)

