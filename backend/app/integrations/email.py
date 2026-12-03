"""Email-to-LIFEKEY ingestion adapter.

Local demonstration: upload/import email attachments (the router accepts files).
NO Gmail/Outlook access without explicit credentials + authorisation.

EmailProvider interface for a future authenticated provider integration.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings


@dataclass
class InboundEmail:
    from_address: str
    subject: str
    received_at: str | None
    body_text: str
    attachments: list[dict]  # {"filename","mime_type","data"(bytes)}


class EmailProvider:
    name = "abstract"

    def status(self) -> dict:
        raise NotImplementedError

    def poll_inbox(self) -> list[InboundEmail]:
        raise NotImplementedError


class LocalImportEmailProvider(EmailProvider):
    """Local demonstration. No live mailbox; attachments are imported manually."""

    name = "local_import"

    def status(self) -> dict:
        return {"provider": self.name, "note": "Local import mode. No Gmail/email provider access. Import .eml/.attachments manually."}

    def poll_inbox(self) -> list[InboundEmail]:
        return []


class IMAPEmailProvider(EmailProvider):
    name = "imap"

    def status(self) -> dict:
        return {"provider": "imap", "configured": bool(settings.EMAIL_IMAP_HOST and settings.EMAIL_IMAP_USER),
                "note": "Authenticated IMAP adapter; requires explicit credentials + user authorisation."}

    def poll_inbox(self) -> list[InboundEmail]:  # pragma: no cover - requires real mailbox
        if not (settings.EMAIL_IMAP_HOST and settings.EMAIL_IMAP_USER and settings.EMAIL_IMAP_PASSWORD):
            raise RuntimeError("IMAP email provider not configured.")
        raise RuntimeError("Live IMAP polling requires a real mailbox; not available in this build.")


def get_email_provider() -> EmailProvider:
    return IMAPEmailProvider() if settings.EMAIL_PROVIDER == "imap" else LocalImportEmailProvider()
