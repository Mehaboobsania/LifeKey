"""Emergency access system.

QR -> resolve identity -> optional patient-controlled public emergency snapshot
(basic minimum-necessary info shared with anyone who scans the QR; logged) ->
authenticate/verify emergency professional or emergency PIN ->
request access + reason -> apply emergency permissions -> restricted profile ->
log + notify -> time-limited session -> expiry + revocation.

A QR scan alone NEVER proves someone is a doctor and NEVER grants full-record access.
The QR itself contains only a secure identifier/URL, never raw medical data.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.config import settings
from app.core.security import generate_secure_token, hash_password, verify_password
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


class EmergencyPinNotEnabled(ValueError):
    """This patient has not set an emergency PIN (PIN/break-glass access is off)."""


class EmergencyPinLocked(ValueError):
    """Too many incorrect PIN attempts; temporarily locked."""


class EmergencyPinIncorrect(ValueError):
    """The supplied emergency PIN did not match."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat stored values as UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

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
    # Anyone who scans the QR token (without the emergency PIN) sees the basic
    # emergency snapshot. The patient can turn this off in /app/emergency.
    "show_public_snapshot": True,
}


def emergency_policy_for(patient: PatientProfile) -> dict:
    """Effective emergency-sharing policy: defaults overridden by patient preferences."""
    prefs = patient.preferences or {}
    stored = prefs.get("emergency_policy") if isinstance(prefs, dict) else None
    return {**DEFAULT_EMERGENCY_POLICY, **(stored or {})}


def set_public_snapshot_enabled(db: Session, patient: PatientProfile, enabled: bool, *, actor: User | None = None) -> bool:
    """Patient toggles whether anyone who scans their QR sees the basic emergency snapshot."""
    prefs = dict(patient.preferences or {})
    policy = dict(prefs.get("emergency_policy") or {})
    policy["show_public_snapshot"] = bool(enabled)
    prefs["emergency_policy"] = policy
    patient.preferences = prefs
    db.flush()
    record_audit(db, "emergency_public_snapshot_enabled" if enabled else "emergency_public_snapshot_disabled",
                 actor=actor, resource_type="patient_profile", resource_id=patient.id, patient_id=patient.id,
                 metadata={"show_public_snapshot": bool(enabled)})
    return bool(enabled)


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


PATIENT_CODE_RE = re.compile(r"^LK-([0-9A-F]{10})$")


def normalize_patient_code(value: str) -> str:
    """Accept 'LK-6C321B9E60', 'lk-6c321b9e60', 'LK6C321B9E60' or spaced/dashed variants."""
    compact = re.sub(r"[\s-]+", "", (value or "").strip().upper())
    if compact.startswith("LK") and len(compact) == 12:
        compact = "LK-" + compact[2:]
    return compact


def resolve_subject(db: Session, token_or_code: str) -> tuple[PatientProfile | None, str, str | None]:
    """Resolve the patient from EITHER a QR token/URL token OR the printed patient code.

    Returns (patient, method, qr_identity_id). method is "qr" or "patient_code".
    The patient code is NOT a secret (it is printed on the emergency card); it is
    only ever accepted together with a second factor (the patient's emergency PIN
    for responders without an account) or from a signed-in emergency professional.
    """
    value = (token_or_code or "").strip()
    if not value:
        return None, "", None
    # A responder may paste the full scanned QR link (e.g.
    # "http://192.168.1.20:3000/emergency?token=...") rather than just the token.
    # Accept it by extracting the token query parameter; never use any other part
    # of the pasted link as an identifier.
    token_match = re.search(r"[?&]token=([^&#\s]+)", value)
    if token_match:
        from urllib.parse import unquote

        value = unquote(token_match.group(1)).strip()
    qr = resolve_qr(db, value)
    if qr:
        return db.get(PatientProfile, qr.patient_id), "qr", qr.id
    code = normalize_patient_code(value)
    if PATIENT_CODE_RE.match(code):
        patient = db.query(PatientProfile).filter(PatientProfile.patient_code == code).first()
        if patient:
            return patient, "patient_code", None
    return None, "", None


def request_emergency_access(db: Session, *, qr_token: str, professional: User, reason: str,
                             professional_name: str = "", ip: str = "", user_agent: str = "") -> EmergencyAccessSession:
    """Emergency professional (authenticated, correct role enforced by router) requests access.

    The patient is identified by their QR token OR by their patient code (for when
    the QR link is unavailable). The signed-in professional role is the first factor;
    the request still needs a reason, is logged, time-limited, revocable and notified.
    """
    patient, subject_method, qr_identity_id = resolve_subject(db, qr_token)
    if not patient:
        record_audit(db, "emergency_access_denied", actor=professional, resource_type="qr_identity",
                     success=False, ip_address=ip, user_agent=user_agent,
                     metadata={"reason": "invalid_or_expired_qr_or_code", "method": "account"})
        raise ValueError("Invalid, revoked, or expired QR link, or unknown patient code.")

    sess = EmergencyAccessSession(
        patient_id=patient.id, qr_identity_id=qr_identity_id,
        professional_user_id=professional.id, professional_name=professional_name or professional.full_name,
        token=generate_secure_token(settings.QR_TOKEN_BYTES),
        reason=reason, status="active", scope=EMERGENCY_SCOPE,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.EMERGENCY_SESSION_TTL_MINUTES),
        notified_patient=False, access_method="account",
    )
    db.add(sess)
    db.flush()

    record_audit(db, "emergency_access_granted", actor=professional, resource_type="emergency_access_session",
                 resource_id=sess.id, patient_id=patient.id, ip_address=ip, user_agent=user_agent,
                 metadata={"reason": reason, "professional": sess.professional_name,
                           "subject_method": subject_method, "expires_at": sess.expires_at.isoformat()})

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


# ---------------- Emergency PIN (no-account break-glass access) ----------------
# A responder without a LIFEKEY account needs BOTH the patient's QR token (something
# physically on the patient's phone/card) AND the patient's emergency PIN (known to
# the patient / printed on their emergency card). Possession of the QR alone is not
# enough. Every attempt is logged; a correct entry opens a short, restricted,
# revocable session and notifies the patient.

def _is_trivial_pin(pin: str) -> bool:
    """Reject PINs anyone could guess from the card: 0000, 1111, 1234, 4321, ..."""
    if len(set(pin)) == 1:
        return True
    asc = all(int(pin[i + 1]) == (int(pin[i]) + 1) % 10 for i in range(len(pin) - 1))
    desc = all(int(pin[i + 1]) == (int(pin[i]) - 1) % 10 for i in range(len(pin) - 1))
    return asc or desc


def set_emergency_pin(db: Session, patient: PatientProfile, pin: str, *, actor: User | None = None) -> None:
    pin = (pin or "").strip()
    if not (pin.isdigit() and 4 <= len(pin) <= 8):
        raise ValueError("Emergency PIN must be 4 to 8 digits (numbers only).")
    if _is_trivial_pin(pin):
        raise ValueError("That PIN is too easy to guess. Choose 4 to 8 digits that are not all the same or consecutive (e.g. not 0000, 1111, 1234 or 4321).")
    patient.emergency_pin_hash = hash_password(pin)
    patient.emergency_pin_set_at = _utcnow()
    patient.emergency_pin_failures = 0
    patient.emergency_pin_locked_until = None
    db.flush()
    record_audit(db, "emergency_pin_set", actor=actor, resource_type="patient_profile",
                 resource_id=patient.id, patient_id=patient.id)


def clear_emergency_pin(db: Session, patient: PatientProfile, *, actor: User | None = None) -> None:
    patient.emergency_pin_hash = ""
    patient.emergency_pin_set_at = None
    patient.emergency_pin_failures = 0
    patient.emergency_pin_locked_until = None
    db.flush()
    record_audit(db, "emergency_pin_removed", actor=actor, resource_type="patient_profile",
                 resource_id=patient.id, patient_id=patient.id)


def request_emergency_access_with_pin(
    db: Session, *, qr_token: str, pin: str, responder_name: str, responder_organisation: str = "",
    reason: str, ip: str = "", user_agent: str = "",
) -> EmergencyAccessSession:
    """No-account emergency access: QR token + patient's emergency PIN + responder name + reason."""
    now = _utcnow()
    name = (responder_name or "").strip()
    org = (responder_organisation or "").strip()
    reason_clean = (reason or "").strip()
    if len(name) < 2:
        raise ValueError("Please enter your name so the patient knows who accessed their record.")
    if len(reason_clean) < 3:
        raise ValueError("Please enter the reason for emergency access.")
    if not (pin or "").strip().isdigit():
        raise EmergencyPinIncorrect("Incorrect emergency PIN.")

    # QR token (from the phone/card link) OR the patient code printed on the emergency card.
    patient, subject_method, qr_identity_id = resolve_subject(db, qr_token)
    if not patient:
        record_audit(db, "emergency_access_denied", resource_type="qr_identity", success=False,
                     ip_address=ip, user_agent=user_agent,
                     metadata={"reason": "invalid_or_expired_qr_or_code", "method": "emergency_pin"})
        db.flush()
        raise ValueError("Invalid, revoked, or expired QR link, or unknown patient code.")

    if not patient.emergency_pin_hash:
        record_audit(db, "emergency_access_denied", resource_type="patient_profile", resource_id=patient.id,
                     patient_id=patient.id, success=False, ip_address=ip, user_agent=user_agent,
                     metadata={"reason": "pin_not_enabled", "method": "emergency_pin", "subject_method": subject_method})
        db.flush()
        raise EmergencyPinNotEnabled(
            "This patient has not enabled emergency PIN access. If you are a signed-in emergency "
            "professional, use the professional sign-in instead. In a life-threatening emergency call "
            "local emergency services."
        )

    locked_until = as_utc(patient.emergency_pin_locked_until)
    if locked_until and locked_until > now:
        record_audit(db, "emergency_access_denied", resource_type="patient_profile", resource_id=patient.id,
                     patient_id=patient.id, success=False, ip_address=ip, user_agent=user_agent,
                     metadata={"reason": "pin_locked", "method": "emergency_pin", "subject_method": subject_method})
        db.flush()
        raise EmergencyPinLocked(
            "Too many incorrect PIN attempts. Emergency PIN access is temporarily locked for this patient. "
            "A signed-in emergency professional can still request access, the patient can reset the PIN, "
            "and in a life-threatening emergency call local emergency services."
        )

    if not verify_password((pin or "").strip(), patient.emergency_pin_hash):
        attempts = (patient.emergency_pin_failures or 0) + 1
        if attempts >= settings.EMERGENCY_PIN_MAX_ATTEMPTS:
            patient.emergency_pin_locked_until = now + timedelta(minutes=settings.EMERGENCY_PIN_LOCK_MINUTES)
            patient.emergency_pin_failures = 0
        else:
            patient.emergency_pin_failures = attempts
        record_audit(db, "emergency_access_denied", resource_type="patient_profile", resource_id=patient.id,
                     patient_id=patient.id, success=False, ip_address=ip, user_agent=user_agent,
                     metadata={"reason": "incorrect_pin", "method": "emergency_pin",
                               "subject_method": subject_method, "attempt": attempts})
        db.flush()
        raise EmergencyPinIncorrect(
            "Incorrect emergency PIN. Check the PIN on the patient's emergency card or phone, or ask the patient. "
            "This attempt was logged."
        )

    # Correct PIN: clear counters and open a short, restricted session.
    patient.emergency_pin_failures = 0
    patient.emergency_pin_locked_until = None
    professional_label = f"{name} ({org})" if org else name
    sess = EmergencyAccessSession(
        patient_id=patient.id, qr_identity_id=qr_identity_id,
        professional_user_id=None, professional_name=professional_label,
        token=generate_secure_token(settings.QR_TOKEN_BYTES),
        reason=reason_clean, status="active", scope=EMERGENCY_SCOPE,
        expires_at=now + timedelta(minutes=settings.EMERGENCY_SESSION_TTL_MINUTES),
        notified_patient=False, access_method="emergency_pin",
    )
    db.add(sess)
    db.flush()

    record_audit(db, "emergency_access_granted", resource_type="emergency_access_session",
                 resource_id=sess.id, patient_id=patient.id, ip_address=ip, user_agent=user_agent,
                 metadata={"reason": reason_clean, "professional": sess.professional_name,
                           "responder": name, "organisation": org, "subject_method": subject_method,
                           "expires_at": sess.expires_at.isoformat(), "method": "emergency_pin"})

    notify(db, patient.user_id, type="emergency_access",
           title="Emergency access to your records (emergency PIN)",
           body=f"{sess.professional_name} opened your emergency profile without an account, using your emergency PIN. "
                f"Reason: {reason_clean}. Access expires at {sess.expires_at.isoformat()}. "
                "If this was not a real emergency, revoke it now and change your emergency PIN.",
           link="/app/emergency", patient_id=patient.id)
    sess.notified_patient = True
    db.flush()
    return sess


def find_patients_for_emergency(db: Session, query: str, dob: str = "") -> tuple[str, list[PatientProfile]]:
    """Identity-only patient lookup for a SIGNED-IN emergency professional/doctor/admin.

    Used when the QR code/link is unavailable (unconscious patient, dead phone, lost card).
    Supports:
      - patient code (exact, e.g. LK-6C321B9E60),
      - registered phone number (at least 10 digits, matched on digits only),
      - full name (or part of it) TOGETHER WITH date of birth (YYYY-MM-DD) — the DOB
        requirement stops name-only browsing/enumeration.
    Returns (method, patients). NEVER returns medical data — access still requires a
    logged, reasoned, time-limited request.
    """
    q = (query or "").strip()
    if not q:
        raise ValueError("Enter a phone number, patient code, or the patient's name together with their date of birth.")

    # 1) patient code
    if q.upper().startswith("LK"):
        code = normalize_patient_code(q)
        if PATIENT_CODE_RE.match(code):
            p = db.query(PatientProfile).filter(PatientProfile.patient_code == code).first()
            return "patient_code", ([p] if p else [])
        return "patient_code", []

    # 2) phone number (digits only, at least 10 digits)
    digits = re.sub(r"\D", "", q)
    only_phone_chars = re.fullmatch(r"[\d\s+\-()./]+", q) is not None
    if only_phone_chars and len(digits) >= 10:
        phone_norm = PatientProfile.phone
        for ch in ("-", " ", "(", ")", "+", ".", "/"):
            phone_norm = func.replace(phone_norm, ch, "")
        rows = (db.query(PatientProfile).filter(phone_norm.like(f"%{digits}"))
                .order_by(PatientProfile.created_at.asc()).limit(10).all())
        return "phone", rows
    if only_phone_chars:
        raise ValueError("Enter the full phone number (at least 10 digits), or search by name + date of birth, or by patient code.")

    # 3) name + date of birth
    dob_clean = (dob or "").strip()
    if not dob_clean:
        raise ValueError("To search by name, also enter the patient's date of birth (YYYY-MM-DD). You can also search by phone number or patient code.")
    try:
        dob_val = date.fromisoformat(dob_clean)
    except ValueError as e:
        raise ValueError("Date of birth must be in YYYY-MM-DD format.") from e
    tokens = []
    for raw in re.split(r"\s+", q.lower()):
        t = re.sub(r"[^\w.'-]", "", raw)
        if t:
            tokens.append(t)
    if not tokens or len(q) < 2:
        raise ValueError("Enter the patient's name (at least 2 characters) and date of birth.")
    full = func.lower(PatientProfile.first_name + " " + PatientProfile.last_name)
    query_obj = db.query(PatientProfile).filter(PatientProfile.date_of_birth == dob_val)
    for t in tokens[:4]:
        query_obj = query_obj.filter(full.like(f"%{t}%"))
    return "name_dob", query_obj.order_by(PatientProfile.created_at.asc()).limit(10).all()


def build_emergency_profile(db: Session, patient: PatientProfile, policy: dict | None = None) -> dict:
    """Restricted, minimum-necessary emergency profile. No raw documents."""
    policy = {**emergency_policy_for(patient), **(policy or {})}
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


def build_public_emergency_snapshot(db: Session, patient: PatientProfile) -> dict:
    """Basic emergency field shared with anyone who scans the patient's active QR.

    Deliberately narrower than the full emergency session profile: no raw documents,
    no full timeline/history, no lab results and no appointments. It still honours the
    patient's emergency policy switches and is only returned while the QR is active.
    """
    profile = build_emergency_profile(db, patient)
    return {
        "patient_code": profile["patient_code"],
        "name": profile["name"],
        "date_of_birth": profile["date_of_birth"],
        "blood_group": profile["blood_group"],
        "blood_group_verified": profile["blood_group_verified"],
        "allergies": profile["allergies"],
        "current_and_recent_medications": profile["current_and_recent_medications"],
        "documented_conditions": profile["documented_conditions"],
        "previous_surgeries": profile["previous_surgeries"],
        "emergency_contacts": profile["emergency_contacts"],
        "important_warnings": profile["important_warnings"],
        "unresolved_information": profile["unresolved_information"],
        "not_documented_note": profile["not_documented_note"],
        "connectivity_fallback": profile["connectivity_fallback"],
    }
