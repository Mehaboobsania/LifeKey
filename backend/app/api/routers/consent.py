"""Patient-controlled access & consent endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_self
from app.models import ConsentRecord, User
from app.schemas import ConsentGrantRequest, ConsentOut
from app.services.consent import create_sharing_link, grant_consent, revoke_consent

router = APIRouter(prefix="/consent", tags=["consent"])


@router.get("", response_model=list[ConsentOut])
def list_consent(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    return db.query(ConsentRecord).filter(ConsentRecord.patient_id == p.id).order_by(ConsentRecord.granted_at.desc()).all()


@router.post("", response_model=ConsentOut, status_code=201)
def grant(payload: ConsentGrantRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    grantee_user_id = payload.grantee_user_id
    if payload.grantee_email and not grantee_user_id:
        u = db.query(User).filter(User.email == payload.grantee_email.strip().lower()).first()
        grantee_user_id = u.id if u else None
    c = grant_consent(
        db, p.id, grantee_user_id=grantee_user_id, grantee_role=payload.grantee_role,
        scope=payload.scope, record_ids=payload.record_ids, purpose=payload.purpose, expires_at=payload.expires_at,
        created_by=principal.user, patient_user_id=p.user_id, grantee_notify_user_id=grantee_user_id,
    )
    db.commit(); db.refresh(c)
    return c


@router.post("/{consent_id}/revoke", response_model=ConsentOut)
def revoke(consent_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    c = db.get(ConsentRecord, consent_id)
    if not c or c.patient_id != p.id:
        raise HTTPException(status_code=404, detail="Consent not found.")
    revoke_consent(db, c, actor=principal.user, patient_user_id=p.user_id)
    db.commit(); db.refresh(c)
    return c


@router.get("/scopes")
def scopes():
    from app.core.rbac import ALL_SCOPES

    return {"scopes": ALL_SCOPES}


@router.post("/sharing-link")
def make_sharing_link(payload: ConsentGrantRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    tok = create_sharing_link(db, p.id, scope=payload.scope, record_ids=payload.record_ids, purpose=payload.purpose,
                              ttl_hours=72, created_by=principal.user, max_uses=None)
    db.commit()
    return {"token": tok.token, "scope": tok.scope, "expires_at": tok.expires_at.isoformat() if tok.expires_at else None,
            "url": f"/shared/{tok.token}"}

