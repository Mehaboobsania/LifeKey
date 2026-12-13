"""Outbound email delivery (password reset, security notifications).

Two real modes:
  - "smtp":   send through any SMTP relay (Gmail app password, SES, Postmark,
              Mailgun, Azure Communication Services SMTP, corporate relay, ...).
              Configure SMTP_HOST/PORT/USER/PASSWORD/FROM.
  - "outbox": local development fallback. Writes a .txt file to EMAIL_OUTBOX_DIR
              instead of sending. Clearly reported as not delivered.

No provider is faked: the return value always states the actual delivery mode.
"""
from __future__ import annotations

import os
import re
import smtplib
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from app.core.config import settings


@dataclass
class DeliveryResult:
    delivered: bool
    mode: str
    detail: str
    outbox_path: str = ""


def smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM)


def delivery_mode() -> str:
    """Effective mode: smtp when configured, otherwise outbox."""
    if settings.EMAIL_DELIVERY.strip().lower() == "smtp" and smtp_configured():
        return "smtp"
    return "outbox"


def send_email(to: str, subject: str, body: str, *, html_body: str | None = None) -> DeliveryResult:
    mode = delivery_mode()
    if mode == "smtp":
        return _send_smtp(to, subject, body, html_body)
    return _write_outbox(to, subject, body)


def _send_smtp(to: str, subject: str, body: str, html_body: str | None) -> DeliveryResult:
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    if html_body:
        message.add_alternative(html_body, subtype="html")
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=30) as server:
            server.ehlo()
            if settings.SMTP_STARTTLS:
                server.starttls()
                server.ehlo()
            if settings.SMTP_USER:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(message)
        return DeliveryResult(True, "smtp", f"sent via {settings.SMTP_HOST}:{settings.SMTP_PORT}")
    except Exception as exc:  # noqa: BLE001
        # Never raise into the request path; report the honest failure + keep a copy.
        result = _write_outbox(to, subject, body, prefix="failed-")
        result.delivered = False
        result.detail = f"SMTP delivery failed ({type(exc).__name__}); saved to outbox instead."
        return result


def _write_outbox(to: str, subject: str, body: str, *, prefix: str = "") -> DeliveryResult:
    directory = Path(settings.EMAIL_OUTBOX_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    safe_to = re.sub(r"[^A-Za-z0-9_.@-]", "_", to)[:80]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    path = directory / f"{prefix}{stamp}_{safe_to}.txt"
    path.write_text(
        f"To: {to}\nFrom: {settings.SMTP_FROM}\nSubject: {subject}\n"
        f"Date: {datetime.now(timezone.utc).isoformat()}\n"
        f"Delivery: outbox (NOT emailed)\n\n{body}\n",
        encoding="utf-8",
    )
    return DeliveryResult(False, "outbox", "written to local outbox (not emailed)", str(path))


def outbox_files(limit: int = 20) -> list[str]:
    directory = Path(settings.EMAIL_OUTBOX_DIR)
    if not directory.is_dir():
        return []
    files = sorted(directory.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [str(p) for p in files[:limit]]
