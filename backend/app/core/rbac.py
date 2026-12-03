"""Role-based access control + resource-level authorisation.

Backend-enforced. Hiding frontend elements is NOT sufficient; every protected
endpoint calls these checks. Administrators do NOT automatically receive
unrestricted access to private medical records.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.models import (
    ROLE_ADMIN,
    ROLE_CAREGIVER,
    ROLE_DOCTOR,
    ROLE_EMERGENCY,
    ROLE_FAMILY,
    ROLE_PATIENT,
    ConsentRecord,
    EmergencyAccessSession,
    PatientProfile,
    User,
)

# Scopes a grantee can be given.
ALL_SCOPES = [
    "profile", "identity", "timeline", "documents", "medications", "conditions",
    "allergies", "labs", "consultations", "summaries", "emergency", "appointments",
    "conflicts", "provenance", "add_events", "add_notes", "add_prescriptions", "chat",
]

# Scope required for reading each protected resource type.
RESOURCE_SCOPE_MAP = {
    "profile": "profile",
    "timeline": "timeline",
    "documents": "documents",
    "medications": "medications",
    "conditions": "conditions",
    "allergies": "allergies",
    "labs": "labs",
    "consultations": "consultations",
    "summaries": "summaries",
    "emergency": "emergency",
    "appointments": "appointments",
    "conflicts": "conflicts",
    "provenance": "provenance",
}


class Principal:
    """Authenticated caller."""

    def __init__(self, user: User):
        self.user = user

    @property
    def id(self) -> str:
        return self.user.id

    @property
    def role(self) -> str:
        return self.user.role


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def authenticate_token(db: Session, token: str) -> User | None:
    payload = decode_access_token(token)
    if not payload:
        return None
    user = db.get(User, payload.get("sub"))
    if not user or not user.is_active:
        return None
    return user


def get_patient_profile(db: Session, patient_id: str) -> PatientProfile | None:
    return db.get(PatientProfile, patient_id)


def _patient_user_id(db: Session, patient_id: str) -> str | None:
    p = db.get(PatientProfile, patient_id)
    return p.user_id if p else None


def _active_consent(db: Session, patient_id: str, user_id: str) -> ConsentRecord | None:
    stmt = (
        select(ConsentRecord)
        .where(
            ConsentRecord.patient_id == patient_id,
            ConsentRecord.grantee_user_id == user_id,
            ConsentRecord.status == "active",
        )
        .order_by(ConsentRecord.granted_at.desc())
    )
    now = _utcnow()
    for c in db.execute(stmt).scalars():
        exp = _aware(c.expires_at)
        if exp and exp < now:
            continue
        return c
    return None


def consent_allows(consent: ConsentRecord, scope: str, resource_id: str | None = None) -> bool:
    scopes = consent.scope or []
    scope_ok = "*" in scopes or scope in scopes
    if not scope_ok:
        return False
    record_ids = consent.record_ids or []
    if record_ids and resource_id is not None and resource_id not in record_ids:
        return False
    return True


def has_patient_access(
    db: Session,
    principal: Principal,
    patient_id: str,
    scope: str = "timeline",
    resource_id: str | None = None,
) -> bool:
    """Resource-level authorisation for a patient's data."""
    user = principal.user
    # Patient owns their data.
    if user.role == ROLE_PATIENT and _patient_user_id(db, patient_id) == user.id:
        return True
    # Administrators do NOT get automatic medical access. (separate admin endpoints handle system ops)
    # Doctor / family / caregiver require an active consent grant with matching scope.
    if user.role in (ROLE_DOCTOR, ROLE_FAMILY, ROLE_CAREGIVER, ROLE_EMERGENCY):
        consent = _active_consent(db, patient_id, user.id)
        if consent and consent_allows(consent, scope, resource_id):
            return True
    return False


def require_patient_access(
    db: Session,
    principal: Principal,
    patient_id: str,
    scope: str = "timeline",
    resource_id: str | None = None,
) -> None:
    if not has_patient_access(db, principal, patient_id, scope, resource_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this patient's information.",
        )


def require_role(principal: Principal, *roles: str) -> None:
    if principal.role not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role for this action.")


def require_admin(principal: Principal) -> None:
    require_role(principal, ROLE_ADMIN)


def require_patient_self(db: Session, principal: Principal, patient_id: str) -> PatientProfile:
    p = db.get(PatientProfile, patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found.")
    if principal.role == ROLE_PATIENT and p.user_id == principal.id:
        return p
    raise HTTPException(status_code=403, detail="Only the patient may perform this action.")


def active_emergency_session(db: Session, session_token: str) -> EmergencyAccessSession | None:
    stmt = select(EmergencyAccessSession).where(EmergencyAccessSession.token == session_token)
    sess = db.execute(stmt).scalar_one_or_none()
    if not sess or sess.status != "active":
        return None
    if _aware(sess.expires_at) and _aware(sess.expires_at) < _utcnow():
        sess.status = "expired"
        db.flush()
        return None
    return sess
