"""Patient profile + medical identity endpoints."""
from __future__ import annotations

import io

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access, require_patient_self
from app.core.urls import public_base_url, public_url_candidates
from app.models import PatientProfile, QRIdentity, User
from app.schemas import PatientProfileOut, PatientProfileUpdate
from app.services.emergency import create_or_regenerate_qr, revoke_qr

router = APIRouter(prefix="/patients", tags=["patients"])


def patient_for_user(db: Session, user: User) -> PatientProfile:
    p = db.query(PatientProfile).filter(PatientProfile.user_id == user.id).first()
    if not p:
        raise HTTPException(status_code=404, detail="No patient profile for this user.")
    return p


@router.get("/me", response_model=PatientProfileOut)
def my_profile(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    return patient_for_user(db, principal.user)


@router.put("/me", response_model=PatientProfileOut)
def update_my_profile(payload: PatientProfileUpdate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    data = payload.model_dump(exclude_unset=True)
    # blood group verification is not self-asserted silently; keep flag but mark unverified on change
    if "blood_group" in data and data["blood_group"] != p.blood_group:
        p.blood_group_verified = False
    for k, v in data.items():
        setattr(p, k, v)
    db.flush()
    db.commit()
    db.refresh(p)
    return p


@router.get("/me/identity")
def my_identity(request: Request, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    qr = db.query(QRIdentity).filter(QRIdentity.patient_id == p.id, QRIdentity.status == "active").first()
    base_urls = public_url_candidates(request)
    return {
        "patient_code": p.patient_code,
        "identity_code": p.identity.identity_code if p.identity else None,
        "emergency_qr": _qr_payload(qr, request) if qr else None,
        "qr_base_urls": base_urls,
    }


def _qr_payload(qr: QRIdentity, request: Request | None = None) -> dict:
    access_path = f"/emergency?token={qr.token}"
    base = public_base_url(request)
    return {
        "id": qr.id, "kind": qr.kind, "status": qr.status,
        "created_at": qr.created_at.isoformat(), "expires_at": qr.expires_at.isoformat() if qr.expires_at else None,
        # QR contains ONLY a secure identifier URL, never raw medical data.
        # access_url stays a relative path for existing clients; qr_url is the
        # absolute, phone-reachable URL encoded in the QR image.
        "access_url": access_path,
        "qr_url": f"{base}{access_path}",
        "qr_base_url": base,
        "qr_base_options": public_url_candidates(request),
        "token_hint": qr.token[:6] + "…",
    }


@router.get("/me/qr")
def my_qr(request: Request, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    qr = db.query(QRIdentity).filter(QRIdentity.patient_id == p.id, QRIdentity.status == "active").first()
    if not qr:
        qr = create_or_regenerate_qr(db, p, actor=principal.user)
        db.commit()
    return _qr_payload(qr, request)


@router.get("/me/qr.png")
def my_qr_png(request: Request, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    qr = db.query(QRIdentity).filter(QRIdentity.patient_id == p.id, QRIdentity.status == "active").first()
    if not qr:
        qr = create_or_regenerate_qr(db, p, actor=principal.user)
        db.commit()
    import qrcode

    # Absolute, phone-reachable URL - a relative path or localhost URL is useless when scanned.
    scan_url = f"{public_base_url(request)}/emergency?token={qr.token}"
    img = qrcode.make(scan_url)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@router.post("/me/qr/regenerate")
def regenerate_qr(request: Request, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    qr = create_or_regenerate_qr(db, p, regenerate=True, actor=principal.user)
    db.commit()
    return _qr_payload(qr, request)


@router.post("/me/qr/{qr_id}/revoke")
def revoke_my_qr(qr_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    try:
        revoke_qr(db, p.id, qr_id, actor=principal.user)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    db.commit()
    return {"status": "revoked"}


@router.get("/{patient_id}", response_model=PatientProfileOut)
def get_patient(patient_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_patient_access(db, principal, patient_id, scope="profile")
    p = db.get(PatientProfile, patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return p
