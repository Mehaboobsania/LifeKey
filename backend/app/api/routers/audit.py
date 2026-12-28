"""Audit history + notifications."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal
from app.models import AuditEvent, Notification

router = APIRouter(tags=["audit"])


@router.get("/audit")
def my_audit(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patient's own audit history: who accessed what and when."""
    p = patient_for_user(db, principal.user)
    events = db.query(AuditEvent).filter(AuditEvent.patient_id == p.id).order_by(AuditEvent.created_at.desc()).limit(500).all()
    return [_evt(e) for e in events]


@router.get("/audit/access")
def access_history(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Who accessed which records and when."""
    p = patient_for_user(db, principal.user)
    events = (db.query(AuditEvent)
              .filter(AuditEvent.patient_id == p.id,
                      AuditEvent.action.in_(["document_viewed", "document_original_viewed", "emergency_profile_viewed",
                                             "emergency_public_snapshot_viewed", "patient_viewed", "timeline_viewed",
                                             "emergency_access_granted"]))
              .order_by(AuditEvent.created_at.desc()).all())
    return [_evt(e) for e in events]


def _evt(e: AuditEvent) -> dict:
    return {"id": e.id, "actor_name": e.actor_name, "actor_role": e.actor_role, "action": e.action,
            "resource_type": e.resource_type, "resource_id": e.resource_id, "patient_id": e.patient_id,
            "ip_address": e.ip_address, "success": e.success, "metadata": e.event_metadata, "created_at": e.created_at.isoformat()}


@router.get("/notifications")
def my_notifications(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    ns = db.query(Notification).filter(Notification.user_id == principal.user.id).order_by(Notification.created_at.desc()).limit(200).all()
    return [{"id": n.id, "type": n.type, "title": n.title, "body": n.body, "link": n.link, "is_read": n.is_read, "created_at": n.created_at.isoformat()} for n in ns]


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n and n.user_id == principal.user.id:
        n.is_read = True
        db.commit()
    return {"ok": True}


@router.post("/notifications/read-all")
def mark_all_read(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == principal.user.id, Notification.is_read == False).update({"is_read": True})  # noqa: E712
    db.commit()
    return {"ok": True}
