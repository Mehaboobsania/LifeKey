"""Doctor application endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access, require_role
from app.models import (
    ROLE_DOCTOR,
    Consultation,
    ConsentRecord,
    DoctorProfile,
    PatientProfile,
)
from app.services.memory import add_event
from app.services.provenance import create_provenance

router = APIRouter(prefix="/doctor", tags=["doctor"])


@router.get("/me")
def my_doctor_profile(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(principal, ROLE_DOCTOR)
    dp = db.query(DoctorProfile).filter(DoctorProfile.user_id == principal.user.id).first()
    return {"user": {"id": principal.user.id, "full_name": principal.user.full_name, "email": principal.user.email},
            "profile": _dp(dp) if dp else None}


class DoctorProfileUpdate(BaseModel):
    license_number: str | None = None
    specialization: str | None = None
    hospital: str | None = None
    department: str | None = None

@router.put("/me")
def update_doctor_profile(payload: DoctorProfileUpdate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(principal, ROLE_DOCTOR)
    dp = db.query(DoctorProfile).filter(DoctorProfile.user_id == principal.user.id).first()
    if not dp:
        dp = DoctorProfile(user_id=principal.user.id); db.add(dp)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(dp, k, v)
    db.commit(); db.refresh(dp)
    return _dp(dp)


def _dp(dp: DoctorProfile) -> dict:
    return {"license_number": dp.license_number, "specialization": dp.specialization, "hospital": dp.hospital,
            "department": dp.department, "verified": dp.verified}


@router.get("/patients")
def authorised_patients(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patients who have granted this doctor active access."""
    require_role(principal, ROLE_DOCTOR)
    consents = db.query(ConsentRecord).filter(ConsentRecord.grantee_user_id == principal.user.id, ConsentRecord.status == "active").all()
    out = []
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    for c in consents:
        if c.expires_at and c.expires_at.replace(tzinfo=timezone.utc) < now:
            continue
        p = db.get(PatientProfile, c.patient_id)
        if p:
            out.append({"patient_id": p.id, "patient_code": p.patient_code, "name": f"{p.first_name} {p.last_name}".strip(),
                        "scope": c.scope, "expires_at": c.expires_at.isoformat() if c.expires_at else None, "purpose": c.purpose})
    return out


class NoteCreate(BaseModel):
    title: str
    notes: str = ""
    consultation_date: str | None = None

@router.post("/patients/{patient_id}/notes", status_code=201)
def add_consultation_note(patient_id: str, payload: NoteCreate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(principal, ROLE_DOCTOR)
    require_patient_access(db, principal, patient_id, scope="consultations")
    from datetime import date

    cd = None
    if payload.consultation_date:
        try:
            cd = date.fromisoformat(payload.consultation_date)
        except ValueError:
            cd = None
    prov = create_provenance(db, patient_id, source_type="doctor_note", source_name=payload.title,
                             verification_status="provider_verified", label="doctor_added", supplied_by=principal.user,
                             verified_by=principal.user, confidence=1.0)
    cons = Consultation(patient_id=patient_id, doctor_id=principal.user.id, doctor_name=principal.user.full_name,
                        consultation_date=cd, notes=payload.notes, verification_status="provider_verified",
                        created_by=principal.user.id, provenance_id=prov.id)
    db.add(cons); db.flush()
    evt = add_event(db, patient_id, event_type="consultation", title=payload.title, description=payload.notes,
                    event_date=cd, provider=principal.user.full_name, verification_status="provider_verified",
                    source_type="doctor_added", created_by=principal.user.id, provenance=prov)
    db.commit()
    return {"consultation_id": cons.id, "event_id": evt.id, "status": "added"}


class ShareSummaryRequest(BaseModel):
    title: str
    structured: dict
    notes: str = ""

@router.post("/patients/{patient_id}/share-summary", status_code=201)
def doctor_quick_share(patient_id: str, payload: ShareSummaryRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Doctor Quick Share: add a consultation summary/prescription to patient memory."""
    require_role(principal, ROLE_DOCTOR)
    require_patient_access(db, principal, patient_id, scope="consultations")
    prov = create_provenance(db, patient_id, source_type="doctor_shared", source_name=payload.title,
                             verification_status="provider_verified", label="doctor_added", supplied_by=principal.user,
                             verified_by=principal.user, confidence=1.0)
    evt = add_event(db, patient_id, event_type="consultation", title=payload.title, description=payload.notes,
                    provider=principal.user.full_name, verification_status="provider_verified", source_type="doctor_added",
                    created_by=principal.user.id, provenance=prov)
    db.commit()
    return {"event_id": evt.id, "status": "shared", "note": "Added to patient memory, labelled doctor-added/provider-verified."}
