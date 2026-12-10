"""Registration & login."""
from __future__ import annotations

import secrets

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import settings
from app.core.security import generate_patient_code, hash_password, verify_password
from app.models import (
    ALL_ROLES,
    ROLE_PATIENT,
    ROLE_ADMIN,
    ROLE_CAREGIVER,
    ROLE_DOCTOR,
    ROLE_EMERGENCY,
    ROLE_FAMILY,
    DoctorProfile,
    MedicalIdentity,
    PatientProfile,
    User,
)
from app.services.emergency import create_or_regenerate_qr

PRIVILEGED_ROLES = {ROLE_DOCTOR, ROLE_EMERGENCY, ROLE_ADMIN}
PUBLIC_REGISTERABLE_ROLES = {ROLE_PATIENT, ROLE_FAMILY, ROLE_CAREGIVER}


def register_user(db: Session, *, email: str, password: str, full_name: str, role: str,
                  preferred_language: str, first_name: str, last_name: str, date_of_birth, agree_terms: bool = False) -> User:
    if role not in ALL_ROLES:
        raise ValueError("Invalid role.")
    email_norm = email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise ValueError("An account with this email already exists.")

    is_production = settings.APP_ENV.strip().lower() == "production"
    pending_approval = False

    if is_production:
        if role == ROLE_ADMIN:
            raise ValueError("Administrator accounts cannot be self-registered. An existing admin or secure bootstrap must create them.")
        if role in PRIVILEGED_ROLES:
            # real-world verification: privileged roles are created but inactive until an administrator verifies.
            pending_approval = True

    from datetime import datetime, timezone

    user = User(
        email=email_norm, hashed_password=hash_password(password), full_name=full_name.strip(),
        role=role, preferred_language=preferred_language or "en", is_active=not pending_approval,
        terms_accepted_at=datetime.now(timezone.utc), terms_version="1.0",
    )
    db.add(user)
    db.flush()

    if role == ROLE_PATIENT:
        _create_patient(db, user, first_name=first_name or full_name, last_name=last_name, date_of_birth=date_of_birth, email=email_norm)
    elif role == "doctor":
        db.add(DoctorProfile(user_id=user.id, verified=False))
        db.flush()

    record_audit(db, "user_registered", actor=user, resource_type="user", resource_id=user.id,
                metadata={"role": role, "pending_approval": pending_approval})
    return user


def _create_patient(db: Session, user: User, *, first_name: str, last_name: str, date_of_birth, email: str) -> PatientProfile:
    patient = PatientProfile(
        user_id=user.id,
        patient_code=_unique_patient_code(db),
        first_name=first_name.strip(), last_name=last_name.strip(),
        date_of_birth=date_of_birth, email=email, preferred_language=user.preferred_language,
    )
    db.add(patient)
    db.flush()
    identity = MedicalIdentity(patient_id=patient.id, identity_code=patient.patient_code + "-" + secrets.token_hex(4).upper())
    db.add(identity)
    db.flush()
    # issue emergency QR
    try:
        create_or_regenerate_qr(db, patient, actor=user)
    except Exception:
        pass
    return patient


def _unique_patient_code(db: Session) -> str:
    while True:
        code = generate_patient_code()
        if not db.query(PatientProfile).filter(PatientProfile.patient_code == code).first():
            return code


def authenticate(db: Session, *, email: str, password: str, ip: str = "", user_agent: str = "") -> User | None:
    email_norm = email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not user.is_active or not verify_password(password, user.hashed_password):
        record_audit(db, "login_failed", resource_type="user", resource_id=user.id if user else None,
                     success=False, ip_address=ip, user_agent=user_agent, metadata={"email": email_norm})
        return None
    record_audit(db, "login_success", actor=user, resource_type="user", resource_id=user.id, ip_address=ip, user_agent=user_agent)
    return user



