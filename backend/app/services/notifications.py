"""In-app notifications (+ optional real email delivery when SMTP is configured)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Notification, User


def notify(db: Session, user_id: str, *, type: str, title: str, body: str = "", link: str = "", patient_id: str | None = None) -> Notification:
    n = Notification(user_id=user_id, patient_id=patient_id, type=type, title=title, body=body, link=link)
    db.add(n)
    db.flush()

    if settings.NOTIFY_EMAIL_ENABLED and settings.EMAIL_DELIVERY.strip().lower() == "smtp":
        try:
            from app.integrations.mailer import send_email

            user = db.get(User, user_id)
            if user and user.email:
                text = body or title
                if link:
                    from app.core.urls import effective_frontend_url

                    text += f"\n\nOpen: {effective_frontend_url().rstrip('/')}{link}"
                send_email(user.email, f"LIFEKEY: {title}", text)
        except Exception:
            # Notifications must never break the request path.
            pass
    return n
