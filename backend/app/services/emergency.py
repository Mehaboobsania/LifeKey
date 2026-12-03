"""Emergency access system.

QR -> resolve identity -> authenticate/verify emergency professional ->
request access + reason -> apply emergency permissions -> restricted profile ->
log + notify -> time-limited session -> expiry + revocation.

A QR scan alone NEVER proves someone is a doctor and NEVER grants access.
QR contains only a secure identifier/URL, never raw medical data.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import settings
from app.core.security import generate_secure_token
from app.models import (
    Allergy,
    Appointment,
    Conflict,
    EmergencyAccessSession,
    LaboratoryResult,
    MedicalCondition,
    MedicalEvent,
    Medication,
    PatientProfile,
    QRIdentity,
    User,
)
from app.services.notifications import notify

EMERGENCY_SCOPE = ["allergies", "medications", "conditions", "history", "emergency_contacts", "warnings"]

# what patients control; defaults
DEFAULT_EMERGENCY_POLICY = {
    "show_allergies": True,
    "show_medications": True,
    "show_conditions": True,
    "show_surgeries": True,
    "show_blood_group": True,
    "show_emergency_contacts": True,
    "show_relevant_history": True,
    "show_warnings": True,
}


def create_or_regenerate_qr(db: Session, patient: PatientProfile, *, regenerate: bool = False, actor: User | None = None) -> QRIdentity:
    identity = patient.identity
    if identity is None:
        raise ValueError("Patient has no medical identity.")
    # invalidate existing active QRs on regeneration (protection against copied QR codes)
    existing = db.query(QRIdentity).filter(QRIdentity.patient_id == patient.id, QRIdentity.status == "active").all()
    regenerated_from = None
    if regenerate:
        for q in existing:
            q.status = "revoked"
            q.revoked_at = datetime.now(timezone.utc)
            regenerated_from = q.id
    elif existing:
        return existing[0]

    qr = QRIdentity(
        identity_id=identity.id, patient_id=patient.id,
        token=generate_secure_token(settings.QR_TOKEN_BYTES),
        kind="emergency", status="active",
        regenerated_from_id=regenerated_from,
    )
    db.add(qr)
    db.flush()
    record_audit(db, "qr_regenerated" if regenerate else "qr_created", actor=actor,
                 resource_type="qr_identity", resource_id=qr.id, patient_id=patient.id)
    return qr


def revoke_qr(db: Session, patient_id: str, qr_id: str, actor: User | None = None) -> None:
    qr = db.get(QRIdentity, qr_id)
    if not qr or qr.patient_id != patient_id:
        raise ValueError("QR not found.")
    qr.status = "revoked"
    qr.revoked_at = datetime.now(timezone.utc)
    db.flush()
    record_audit(db, "qr_revoked", actor=actor, resource_type="qr_identity", resource_id=qr.id, patient_id=patient_id)


def resolve_qr(db: Session, token: str) -> QRIdentity | None:
    qr = db.query(QRIdentity).filter(QRIdentity.token == token).first()
    if not qr or qr.status != "active":
        return None
    if qr.expires_at and qr.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
        return None
    return qr


def request_emergency_access(db: Session, *, qr_token: str, professional: User, reason: str,
                             professional_name: str = "", ip: str = "", user_agent: str = "") -> EmergencyAccessSession:
    """Emergency professional (authenticated, correct role enforced by router) requests access."""
    qr = resolve_qr(db, qr_token)
    if not qr:
        record_audit(db, "emergency_access_denied", actor=professional, resource_type="qr_identity",
                     success=False, ip_address=ip, user_agent=user_agent, metadata={"reason": "invalid_or_expired_qr"})
        raise ValueError("Invalid, revoked, or expired QR token.")

    patient = db.get(PatientProfile, qr.patient_id)
    policy = dict(DEFAULT_EMERGENCY_POLICY)
    policy.update((patient.preferences or {}).get("emergency_policy", {}) if patient else {})

    sess = EmergencyAccessSession(
        patient_id=qr.patient_id, qr_identity_id=qr.id,
        professional_user_id=professional.id, professional_name=professional_name or professional.full_name,
        token=generate_secure_token(settings.QR_TOKEN_BYTES),
        reason=reason, status="active", scope=EMERGENCY_SCOPE,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.EMERGENCY_SESSION_TTL_MINUTES),
        notified_patient=False,
    )
    db.add(sess)
    db.flush()

    record_audit(db, "emergency_access_granted", actor=professional, resource_type="emergency_access_session",
                 resource_id=sess.id, patient_id=qr.patient_id, ip_address=ip, user_agent=user_agent,
                 metadata={"reason": reason, "professional": sess.professional_name, "expires_at": sess.expires_at.isoformat()})

    # notify patient + designated contact info presence
    if patient:
        notify(db, patient.user_id, type="emergency_access",
               title="Emergency access to your records",
               body=f"{sess.professional_name} requested emergency access. Reason: {reason}. "
                    f"Access expires at {sess.expires_at.isoformat()}. You can revoke it.",
               link="/app/emergency", patient_id=patient.id)
        sess.notified_patient = True
        db.flush()
    return sess


def revoke_emergency_session(db: Session, session_id: str, patient_id: str, actor: User | None = None) -> None:
    sess = db.get(EmergencyAccessSession, session_id)
    if not sess or sess.patient_id != patient_id:
        raise ValueError("Emergency session not found.")
    sess.status = "revoked"
    sess.revoked_at = datetime.now(timezone.utc)
    db.flush()
    record_audit(db, "emergency_access_revoked", actor=actor, resource_type="emergency_access_session",
                 resource_id=sess.id, patient_id=patient_id)


def build_emergency_profile(db: Session, patient: PatientProfile, policy: dict | None = None) -> dict:
    """Restricted, minimum-necessary emergency profile. No raw documents."""
    policy = {**DEFAULT_EMERGENCY_POLICY, **((patient.preferences or {}).get("emergency_policy", {})), **(policy or {})}
    pid = patient.id

    allergies = [{"allergen": a.allergen, "reaction": a.reaction, "severity": a.severity}
                 for a in db.query(Allergy).filter(Allergy.patient_id == pid).all()] if policy["show_allergies"] else []

    # current + recently recorded medications
    meds_q = db.query(Medication).filter(Medication.patient_id == pid).order_by(Medication.start_date.desc().nullslast()).limit(50).all() if policy["show_medications"] else []
    meds = [{"name": m.name, "dosage": m.dosage, "frequency": m.frequency, "route": m.route,
             "status": m.status, "start_date": m.start_date.isoformat() if m.start_date else None,
             "verification_status": m.verification_status} for m in meds_q]

    conditions = [{"name": c.name, "status": c.status, "verification_status": c.verification_status}
                  for c in db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).all()] if policy["show_conditions"] else []

    surgeries = [{"title": e.title, "date": e.event_date.isoformat() if e.event_date else None}
                 for e in db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid, MedicalEvent.event_type == "surgery").all()] if policy["show_surgeries"] else []

    warnings = []
    # important medical warnings
    for a in allergies:
        if a.get("severity") in ("high", "severe", "critical"):
            warnings.append(f"Severe allergy: {a['allergen']}")
    if allergies and not warnings:
        warnings.append("Documented allergies present — see list.")
    # unresolved conflicts relevant
    open_conflicts = db.query(Conflict).filter(Conflict.patient_id == pid, Conflict.status == "open").count()
    unresolved = f"{open_conflicts} unresolved information item(s) flagged for review." if open_conflicts else None

    recent_labs = [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None}
                   for r in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).order_by(LaboratoryResult.result_date.desc().nullslast()).limit(10).all()]

    history = [{"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None}
               for e in db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).order_by(MedicalEvent.event_date.desc().nullslast()).limit(15).all()] if policy["show_relevant_history"] else []

    appts = [{"title": a.title, "date": a.appointment_date.isoformat() if a.appointment_date else None}
             for a in db.query(Appointment).filter(Appointment.patient_id == pid).limit(5).all()]

    contacts = []
    if policy["show_emergency_contacts"]:
        if patient.emergency_contact_name or patient.emergency_contact_phone:
            contacts.append({"name": patient.emergency_contact_name, "phone": patient.emergency_contact_phone, "relation": patient.emergency_contact_relation})

    profile = {
        "patient_code": patient.patient_code,
        "name": f"{patient.first_name} {patient.last_name}".strip() or "Patient",
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "blood_group": patient.blood_group if policy["show_blood_group"] and patient.blood_group_verified else (patient.blood_group if policy["show_blood_group"] else None),
        "blood_group_verified": patient.blood_group_verified,
        "allergies": allergies,
        "current_and_recent_medications": meds,
        "documented_conditions": conditions,
        "previous_surgeries": surgeries,
        "recent_lab_results": recent_labs,
        "relevant_history": history,
        "upcoming_appointments": appts,
        "emergency_contacts": contacts,
        "important_warnings": warnings if policy["show_warnings"] else [],
        "unresolved_information": unresolved,
        "not_documented_note": "Absence of information here means it is NOT documented in LIFEKEY, not that it does not exist.",
        "connectivity_fallback": "If this device cannot reach LIFEKEY, use printed emergency info / contact listed emergency contact; verify clinically.",
    }
    return profile
