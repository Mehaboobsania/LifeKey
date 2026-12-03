"""In-app notifications."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Notification


def notify(db: Session, user_id: str, *, type: str, title: str, body: str = "", link: str = "", patient_id: str | None = None) -> Notification:
    n = Notification(user_id=user_id, patient_id=patient_id, type=type, title=title, body=body, link=link)
    db.add(n)
    db.flush()
    return n
