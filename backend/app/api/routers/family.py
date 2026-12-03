"""Family member & caregiver access. Invitation -> acceptance -> scoped consent -> revocation."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal
from app.models import CaregiverRelationship, FamilyRelationship, User
from app.services.consent import grant_consent, revoke_consent

router = APIRouter(tags=["family"])

DEFAULT_FAMILY_SCOPE = ["timeline", "medications", "appointments", "allergies"]
DEFAULT_CAREGIVER_SCOPE = ["medications", "appointments"]


class InviteRequest(BaseModel):
    invited_email: str
    relationship_type: str = ""
    scope: list[str] | None = None
    purpose: str = ""


def _consent_model():
    from app.models import ConsentRecord

    return ConsentRecord


# ---------- Family ----------
@router.get("/family")
def list_family(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    return [_fam(r) for r in db.query(FamilyRelationship).filter(FamilyRelationship.patient_id == p.id).all()]

@router.post("/family/invite", status_code=201)
def invite_family(payload: InviteRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _invite(db, principal, payload, kind="family", default_scope=DEFAULT_FAMILY_SCOPE)

@router.post("/family/{rel_id}/accept")
def accept_family(rel_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _accept(db, principal, rel_id, FamilyRelationship, "family_member", DEFAULT_FAMILY_SCOPE, kind="family")

@router.post("/family/{rel_id}/revoke")
def revoke_family(rel_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _revoke(db, principal, rel_id, FamilyRelationship)


def _fam(r: FamilyRelationship) -> dict:
    return {"id": r.id, "invited_email": r.invited_email, "relationship_type": r.relationship_type, "status": r.status,
            "member_user_id": r.member_user_id, "invited_at": r.invited_at.isoformat(), "accepted_at": r.accepted_at.isoformat() if r.accepted_at else None}


# ---------- Caregiver ----------
@router.get("/caregivers")
def list_caregivers(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    return [{"id": r.id, "invited_email": r.invited_email, "relationship_type": r.relationship_type, "status": r.status,
             "member_user_id": r.member_user_id, "invited_at": r.invited_at.isoformat(), "accepted_at": r.accepted_at.isoformat() if r.accepted_at else None}
            for r in db.query(CaregiverRelationship).filter(CaregiverRelationship.patient_id == p.id).all()]

@router.post("/caregivers/invite", status_code=201)
def invite_caregiver(payload: InviteRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _invite(db, principal, payload, kind="caregiver", default_scope=DEFAULT_CAREGIVER_SCOPE)

@router.post("/caregivers/{rel_id}/accept")
def accept_caregiver(rel_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _accept(db, principal, rel_id, CaregiverRelationship, "caregiver", DEFAULT_CAREGIVER_SCOPE, kind="caregiver")

@router.post("/caregivers/{rel_id}/revoke")
def revoke_caregiver(rel_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _revoke(db, principal, rel_id, CaregiverRelationship)


# ---------- shared ----------
def _invite(db: Session, principal: Principal, payload: InviteRequest, kind: str, default_scope: list[str]):
    p = patient_for_user(db, principal.user)
    member = db.query(User).filter(User.email == payload.invited_email.strip().lower()).first()
    model = FamilyRelationship if kind == "family" else CaregiverRelationship
    scope = payload.scope or default_scope
    rel = model(patient_id=p.id, member_user_id=None, invited_email=payload.invited_email,
                relationship_type=payload.relationship_type, status="invited")
    # stash intended scope on relationship purpose via consent at accept time; keep minimal: store in invited... use a transient attribute
    rel._pending_scope = scope  # type: ignore[attr-defined]
    rel._pending_purpose = payload.purpose  # type: ignore[attr-defined]
    db.add(rel); db.flush()
    # persist intended scope in a not-yet-active consent record
    from app.models import ConsentRecord

    consent = ConsentRecord(patient_id=p.id, grantee_user_id=None, grantee_role=("family_member" if kind == "family" else "caregiver"),
                            scope=scope, record_ids=[], purpose=payload.purpose or f"{kind} access", status="pending",
                            created_by=principal.user.id)
    db.add(consent); db.flush()
    rel.consent_id = consent.id
    db.commit(); db.refresh(rel)
    return {"id": rel.id, "status": rel.status, "invited_email": rel.invited_email, "consent_id": consent.id, "scope": scope,
            "note": "Invitation sent. Access is granted only after the invitee accepts; scoped; revocable. "
                    + ("A user with this email can accept." if member else "No LIFEKEY account with this email yet; they can register then accept.")}


def _accept(db: Session, principal: Principal, rel_id: str, model, role: str, default_scope: list[str], kind: str):
    rel = db.get(model, rel_id)
    if not rel or rel.status == "revoked":
        raise HTTPException(status_code=404, detail="Invitation not found.")
    if rel.invited_email.strip().lower() != principal.user.email.strip().lower():
        raise HTTPException(status_code=403, detail="This invitation is not for your account.")
    patient_user = _patient_user(db, rel.patient_id)
    rel.member_user_id = principal.user.id
    rel.status = "active"
    rel.accepted_at = datetime.now(timezone.utc)
    # activate pending consent
    consent = db.get(_consent_model(), rel.consent_id) if rel.consent_id else None
    if consent:
        consent.grantee_user_id = principal.user.id
        consent.status = "active"
        scope = consent.scope or default_scope
    else:
        scope = default_scope
        c = grant_consent(db, rel.patient_id, grantee_user_id=principal.user.id, grantee_role=role, scope=scope,
                          record_ids=[], purpose=f"{kind} access", expires_at=None, created_by=None,
                          patient_user_id=patient_user, grantee_notify_user_id=principal.user.id)
        rel.consent_id = c.id
    db.commit(); db.refresh(rel)
    return {"id": rel.id, "status": "active", "note": "Invitation accepted. Access scoped; patient can revoke."}


def _revoke(db: Session, principal: Principal, rel_id: str, model):
    p = patient_for_user(db, principal.user)
    rel = db.get(model, rel_id)
    if not rel or rel.patient_id != p.id:
        raise HTTPException(status_code=404, detail="Not found.")
    rel.status = "revoked"; rel.revoked_at = datetime.now(timezone.utc)
    if rel.consent_id:
        c = db.get(_consent_model(), rel.consent_id)
        if c and c.status == "active":
            revoke_consent(db, c, actor=principal.user, patient_user_id=p.user_id)
    db.commit()
    return {"status": "revoked"}


def _patient_user(db: Session, patient_id: str) -> str:
    from app.models import PatientProfile

    p = db.get(PatientProfile, patient_id)
    return p.user_id if p else ""


# ---------- member views (linked patients) ----------
@router.get("/family/patients")
def linked_patients_family(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _linked(db, principal, FamilyRelationship)

@router.get("/caregiver/patients")
def linked_patients_caregiver(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return _linked(db, principal, CaregiverRelationship)

def _linked(db: Session, principal: Principal, model):
    rows = db.query(model).filter(model.member_user_id == principal.id, model.status == "active").all()
    from app.models import PatientProfile

    out = []
    for r in rows:
        p = db.get(PatientProfile, r.patient_id)
        if p:
            out.append({"patient_id": p.id, "patient_code": p.patient_code, "name": f"{p.first_name} {p.last_name}".strip(), "relationship_type": r.relationship_type})
    return out


# ---------- my invitations (invitee side) ----------
@router.get("/family/invitations")
def my_family_invitations(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(FamilyRelationship).filter(FamilyRelationship.invited_email == principal.user.email.lower(), FamilyRelationship.status == "invited").all()
    return [_fam(r) for r in rows]

@router.get("/caregiver/invitations")
def my_caregiver_invitations(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(CaregiverRelationship).filter(CaregiverRelationship.invited_email == principal.user.email.lower(), CaregiverRelationship.status == "invited").all()
    return [{"id": r.id, "invited_email": r.invited_email, "status": r.status} for r in rows]
