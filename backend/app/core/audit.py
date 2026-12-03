"""Append-only audit logging for security- and medical-relevant events."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditEvent, User


def record_audit(
    db: Session,
    action: str,
    *,
    actor: User | None = None,
    resource_type: str = "",
    resource_id: str | None = None,
    patient_id: str | None = None,
    ip_address: str = "",
    user_agent: str = "",
    success: bool = True,
    metadata: dict | None = None,
) -> AuditEvent:
    evt = AuditEvent(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else "",
        actor_name=actor.full_name if actor else "",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        ip_address=ip_address,
        user_agent=user_agent[:255] if user_agent else "",
        success=success,
        event_metadata=metadata or {},
    )
    db.add(evt)
    db.flush()
    return evt
