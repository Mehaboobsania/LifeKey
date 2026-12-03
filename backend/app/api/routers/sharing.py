"""Expiring access links (sharing) — backend-enforced scope."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.db import get_db
from app.models import AccessToken, MedicalDocument, MedicalEvent, PatientProfile

router = APIRouter(prefix="/shared", tags=["sharing"])


@router.get("/{token}")
def view_shared(token: str, db: Session = Depends(get_db)):
    tok = db.query(AccessToken).filter(AccessToken.token == token).first()
    if not tok or tok.revoked:
        raise HTTPException(status_code=404, detail="Link invalid or revoked.")
    if tok.expires_at and tok.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Link expired.")
    if tok.max_uses is not None and tok.use_count >= tok.max_uses:
        raise HTTPException(status_code=410, detail="Link use limit reached.")

    patient = db.get(PatientProfile, tok.patient_id)
    scope = tok.scope or []
    data: dict = {"patient_code": patient.patient_code if patient else None, "scope": scope, "purpose": tok.purpose,
                  "expires_at": tok.expires_at.isoformat() if tok.expires_at else None}

    if "timeline" in scope or "*" in scope:
        evts = db.query(MedicalEvent).filter(MedicalEvent.patient_id == tok.patient_id).order_by(MedicalEvent.event_date.desc().nullslast()).all()
        data["events"] = [{"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None,
                           "verification_status": e.verification_status} for e in evts]
    if "documents" in scope or "*" in scope:
        docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == tok.patient_id).all()
        data["documents"] = [{"id": d.id, "title": d.title, "type": d.doc_type, "date": d.document_date.isoformat() if d.document_date else None} for d in docs]

    tok.use_count += 1
    record_audit(db, "sharing_link_used", resource_type="access_token", resource_id=tok.id, patient_id=tok.patient_id)
    db.commit()
    return data
