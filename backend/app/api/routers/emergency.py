"""Emergency access system endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import emergency_rate_limit, get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.ratelimit import client_ip
from app.core.rbac import Principal, active_emergency_session
from app.models import ROLE_ADMIN, ROLE_DOCTOR, ROLE_EMERGENCY, EmergencyAccessSession, PatientProfile, QRIdentity
from app.schemas import (
    EmergencyBreakGlassRequest,
    EmergencyPinSet,
    EmergencyPublicSnapshotToggle,
    EmergencyRequestAccess,
    EmergencySessionOut,
)
from app.services.emergency import (
    EmergencyPinIncorrect,
    EmergencyPinLocked,
    EmergencyPinNotEnabled,
    as_utc,
    build_emergency_profile,
    build_public_emergency_snapshot,
    clear_emergency_pin,
    emergency_policy_for,
    find_patients_for_emergency,
    request_emergency_access,
    request_emergency_access_with_pin,
    resolve_subject,
    revoke_emergency_session,
    set_emergency_pin,
    set_public_snapshot_enabled,
)

router = APIRouter(prefix="/emergency", tags=["emergency"])

EMERGENCY_ROLES = {ROLE_EMERGENCY, ROLE_DOCTOR, ROLE_ADMIN}


@router.get("/resolve")
def resolve(token: str, request: Request, db: Session = Depends(get_db), _rl=Depends(emergency_rate_limit)):
    """Resolve a QR token (or the printed patient code) to a minimal emergency identity.

    NO medical data. NO access granted. Accepting the patient code here lets a
    responder check the code printed on the emergency card before entering the PIN.
    """
    patient, method, _qr_id = resolve_subject(db, token)
    if not patient:
        raise HTTPException(status_code=404, detail="Invalid, revoked, or expired QR link, or unknown patient code.")
    public_snapshot = bool(emergency_policy_for(patient).get("show_public_snapshot", True))
    return {
        "resolved": True,
        "method": method,
        "patient_code": patient.patient_code,
        "pin_enabled": bool(patient.emergency_pin_hash),
        "public_snapshot_available": public_snapshot,
        "message": (
            "Emergency identity resolved. If the patient enabled it, a basic public emergency snapshot is shown separately. "
            "Opening the restricted emergency profile requires a logged emergency-access request: either a signed-in "
            "emergency professional, or the patient's emergency PIN."
        ),
        "requires_authentication": True,
        "requires_reason": True,
        "note": "Knowing a QR link or patient code does not prove you are a clinician or grant full-record access on its own.",
    }


@router.get("/public-snapshot", dependencies=[Depends(emergency_rate_limit)])
def public_emergency_snapshot(token: str, request: Request, db: Session = Depends(get_db)):
    """Basic emergency information for anyone who scans the patient's active QR.

    Accepted ONLY with the high-entropy QR token (never the printed patient code).
    The patient controls this with emergency_policy.show_public_snapshot (on by
    default) and can turn it off at any time. The QR image itself still contains no
    medical data. Every view is recorded in the patient's audit log. This snapshot is
    deliberately narrower than the PIN/professional emergency profile: no documents,
    no full history, no laboratory results and no appointments.
    """
    patient, method, _qr_id = resolve_subject(db, token)
    if not patient or method != "qr":
        raise HTTPException(status_code=404, detail="Invalid, revoked, or expired QR link.")
    if not emergency_policy_for(patient).get("show_public_snapshot", True):
        return {
            "available": False,
            "patient_code": patient.patient_code,
            "message": (
                "This patient has turned off the public emergency snapshot. Use the patient's emergency PIN or a "
                "signed-in emergency professional account, or call local emergency services."
            ),
        }
    profile = build_public_emergency_snapshot(db, patient)
    record_audit(db, "emergency_public_snapshot_viewed", resource_type="patient_profile", resource_id=patient.id,
                 patient_id=patient.id, ip_address=client_ip(request), user_agent=request.headers.get("user-agent", ""),
                 metadata={"method": method, "scope": "public_snapshot"})
    db.commit()
    return {
        "available": True,
        "profile": profile,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Basic emergency snapshot shared because this patient enabled it for anyone who scans their QR. "
            "This view is logged. It is not the full record; verify clinically. In a life-threatening emergency "
            "call local emergency services."
        ),
    }


@router.get("/lookup", dependencies=[Depends(emergency_rate_limit)])
def lookup_patient(
    request: Request,
    q: str = "",
    dob: str = "",
    principal: Principal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Find a patient WITHOUT their QR code/link — signed-in emergency professionals only.

    Search by registered phone number, patient code, or full name + date of birth.
    Returns identity confirmation fields ONLY (no medical data). Every matched patient's
    audit history records the lookup; actual record access still needs a separate
    reasoned, logged, time-limited emergency access request.
    """
    if principal.role not in EMERGENCY_ROLES:
        raise HTTPException(status_code=403, detail="Only signed-in emergency medical personnel (or doctor/admin) may search for a patient. Ask the patient or their family for the QR link or emergency card instead.")
    try:
        method, patients = find_patients_for_emergency(db, q, dob)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    results = [{
        "patient_code": p.patient_code,
        "name": f"{p.first_name} {p.last_name}".strip() or "Patient",
        "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
        "pin_enabled": bool(p.emergency_pin_hash),
    } for p in patients]
    ip, ua = client_ip(request), request.headers.get("user-agent", "")
    if patients:
        for p in patients:
            record_audit(db, "emergency_patient_lookup", actor=principal.user, resource_type="patient_profile",
                         resource_id=p.id, patient_id=p.id, ip_address=ip, user_agent=ua,
                         metadata={"method": method})
    else:
        record_audit(db, "emergency_patient_lookup", actor=principal.user, resource_type="patient_profile",
                     ip_address=ip, user_agent=ua, metadata={"method": method, "matches": 0})
    db.commit()
    return {
        "method": method,
        "results": results,
        "note": "Identity check only — no medical information is shown until you request access with a reason. That request is logged and the patient is notified.",
    }


@router.post("/break-glass", response_model=EmergencySessionOut, dependencies=[Depends(emergency_rate_limit)])
def break_glass_access(payload: EmergencyBreakGlassRequest, request: Request, db: Session = Depends(get_db)):
    """Emergency access for a responder WITHOUT a LIFEKEY account.

    Requires the patient's QR token (scanned from the patient's phone/card) OR the
    patient code printed on their emergency card, AND the patient's personal emergency
    PIN, plus the responder's name, a reason and an explicit attestation. Wrong PINs are counted and lock PIN access temporarily for
    that patient. Every attempt is audited; a successful session is short-lived,
    restricted to the minimum-necessary emergency profile, revocable by the patient,
    and the patient is notified.
    """
    if not payload.attestation:
        raise HTTPException(status_code=400, detail="Please confirm this is a genuine emergency and that you are authorised to provide emergency care.")
    try:
        sess = request_emergency_access_with_pin(
            db, qr_token=payload.token.strip(), pin=payload.pin.strip(),
            responder_name=payload.responder_name, responder_organisation=payload.responder_organisation,
            reason=payload.reason, ip=client_ip(request), user_agent=request.headers.get("user-agent", ""),
        )
    except EmergencyPinLocked as e:
        db.commit()  # persist the denied-attempt audit row
        raise HTTPException(status_code=423, detail=str(e)) from e
    except EmergencyPinIncorrect as e:
        db.commit()  # persist attempt counter + audit row (otherwise rollback hides lockout)
        raise HTTPException(status_code=403, detail=str(e)) from e
    except EmergencyPinNotEnabled as e:
        db.commit()
        raise HTTPException(status_code=403, detail=str(e)) from e
    except ValueError as e:
        db.commit()
        raise HTTPException(status_code=400, detail=str(e)) from e
    patient = db.get(PatientProfile, sess.patient_id)
    expires = as_utc(sess.expires_at)
    code = patient.patient_code if patient else ""
    db.commit()
    return EmergencySessionOut(
        session_token=sess.token, expires_at=expires, patient_code=code,
        scope=sess.scope,
        note="Time-limited emergency session opened with the patient's emergency PIN. All access logged. Patient notified.",
    )


@router.post("/pin", dependencies=[])
def set_my_emergency_pin(payload: EmergencyPinSet, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patient enables/changes the emergency PIN used by responders who have no account."""
    p = patient_for_user(db, principal.user)
    try:
        set_emergency_pin(db, p, payload.pin, actor=principal.user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()
    return {"enabled": True, "set_at": as_utc(p.emergency_pin_set_at).isoformat() if p.emergency_pin_set_at else None,
            "note": "Emergency PIN saved. Anyone who has both your QR code and this PIN can open your emergency profile in a real emergency; every use is logged and notifies you."}


@router.delete("/pin")
def remove_my_emergency_pin(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    clear_emergency_pin(db, p, actor=principal.user)
    db.commit()
    return {"enabled": False, "note": "Emergency PIN removed. Responders without a LIFEKEY account can no longer open your emergency profile."}


@router.get("/pin/status")
def my_emergency_pin_status(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.emergency import as_utc as _as_utc

    p = patient_for_user(db, principal.user)
    locked = _as_utc(p.emergency_pin_locked_until)
    from datetime import datetime, timezone

    locked_active = bool(locked and locked > datetime.now(timezone.utc))
    return {
        "enabled": bool(p.emergency_pin_hash),
        "set_at": as_utc(p.emergency_pin_set_at).isoformat() if p.emergency_pin_set_at else None,
        "locked": locked_active,
        "locked_until": locked.isoformat() if locked_active and locked else None,
        "failed_attempts": p.emergency_pin_failures or 0,
    }


@router.get("/public-snapshot/status")
def my_public_snapshot_status(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patient checks whether anyone scanning their QR sees the basic emergency snapshot."""
    p = patient_for_user(db, principal.user)
    return {
        "enabled": bool(emergency_policy_for(p).get("show_public_snapshot", True)),
        "note": "When ON, anyone who scans your active QR can see basic emergency information (allergies, medicines, conditions, blood group, emergency contact and warnings) without a PIN. Every view is logged. Turn OFF to require the emergency PIN or a signed-in emergency professional.",
    }


@router.post("/public-snapshot")
def set_my_public_snapshot(payload: EmergencyPublicSnapshotToggle, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patient turns the public QR emergency snapshot on or off."""
    p = patient_for_user(db, principal.user)
    enabled = set_public_snapshot_enabled(db, p, payload.enabled, actor=principal.user)
    db.commit()
    return {
        "enabled": enabled,
        "note": (
            "Public emergency snapshot is ON. Anyone who scans your QR can see basic emergency information without a PIN; every view is logged."
            if enabled else
            "Public emergency snapshot is OFF. Scanning your QR now shows no medical information until the emergency PIN or a signed-in emergency professional is used."
        ),
    }


@router.post("/request-access", response_model=EmergencySessionOut, dependencies=[Depends(emergency_rate_limit)])
def request_access(payload: EmergencyRequestAccess, request: Request, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if principal.role not in EMERGENCY_ROLES:
        raise HTTPException(status_code=403, detail="Only authenticated emergency medical personnel (or doctor/admin) may request emergency access.")
    try:
        sess = request_emergency_access(
            db, qr_token=payload.token, professional=principal.user, reason=payload.reason,
            professional_name=payload.professional_name, ip=client_ip(request), user_agent=request.headers.get("user-agent", ""),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    patient = db.get(PatientProfile, sess.patient_id)
    expires = as_utc(sess.expires_at)
    code = patient.patient_code if patient else ""
    db.commit()
    return EmergencySessionOut(
        session_token=sess.token, expires_at=expires, patient_code=code,
        scope=sess.scope, note="Time-limited emergency session. All access logged. Patient notified.",
    )


@router.get("/profile", dependencies=[Depends(emergency_rate_limit)])
def emergency_profile(session_token: str, request: Request, db: Session = Depends(get_db)):
    sess = active_emergency_session(db, session_token)
    if not sess:
        raise HTTPException(status_code=401, detail="Emergency session invalid, expired, or revoked.")
    patient = db.get(PatientProfile, sess.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    profile = build_emergency_profile(db, patient)
    record_audit(db, "emergency_profile_viewed", resource_type="emergency_access_session", resource_id=sess.id,
                 patient_id=sess.patient_id, ip_address=client_ip(request), user_agent=request.headers.get("user-agent", ""),
                 metadata={"professional": sess.professional_name})
    db.commit()
    return {"session_expires_at": as_utc(sess.expires_at).isoformat(), "profile": profile}


@router.post("/revoke")
def revoke_session(session_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    try:
        revoke_emergency_session(db, session_id, p.id, actor=principal.user)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    db.commit()
    return {"status": "revoked"}


@router.get("/sessions")
def my_emergency_sessions(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    sess = db.query(EmergencyAccessSession).filter(EmergencyAccessSession.patient_id == p.id).order_by(EmergencyAccessSession.created_at.desc()).all()
    return [{"id": s.id, "professional": s.professional_name, "reason": s.reason, "status": s.status,
             "access_method": s.access_method or "account",
             "created_at": as_utc(s.created_at).isoformat(), "expires_at": as_utc(s.expires_at).isoformat(),
             "notified_patient": s.notified_patient} for s in sess]


@router.get("/profile/preview")
def my_emergency_profile_preview(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    return build_emergency_profile(db, p)


@router.get("/card")
def emergency_card_pdf(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Printable offline emergency card (restricted minimum-necessary + QR url). NOT raw records."""
    import io

    from fastapi import Response
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    from app.services.emergency import build_emergency_profile

    patient = patient_for_user(db, principal.user)
    prof = build_emergency_profile(db, patient)
    qr = db.query(QRIdentity).filter(QRIdentity.patient_id == patient.id, QRIdentity.status == "active").first()

    buf = io.BytesIO(); c = canvas.Canvas(buf, pagesize=A4); w, h = A4
    c.setFont("Helvetica-Bold", 16); c.drawString(15 * mm, h - 18 * mm, "LIFEKEY EMERGENCY CARD")
    c.setFont("Helvetica", 9); c.drawString(15 * mm, h - 25 * mm, "Restricted minimum-necessary. NOT raw records. Verify clinically. Not medical advice.")
    y = h - 38 * mm
    def line(txt, bold=False, gap=5.5):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10); c.drawString(15 * mm, y, str(txt)[:110]); y -= gap
    line(f"Name: {prof['name']}", True); line(f"Patient code: {prof['patient_code']}"); line(f"DOB: {prof['date_of_birth'] or 'n/a'}   Blood group: {prof['blood_group'] or 'n/a'} {'(verified)' if prof['blood_group_verified'] else '(unverified)'}")
    line("Allergies:", True)
    for a in prof["allergies"][:8]:
        line(f"- {a['allergen']} {a['reaction']} {a['severity']}")
    if not prof["allergies"]: line("- Not documented")
    line("Current/recent medications:", True)
    for m in prof["current_and_recent_medications"][:10]:
        line(f"- {m['name']} {m['dosage']} {m['frequency']}")
    if not prof["current_and_recent_medications"]: line("- Not documented")
    line("Conditions:", True)
    for cnd in prof["documented_conditions"][:8]:
        line(f"- {cnd['name']}")
    if not prof["documented_conditions"]: line("- Not documented")
    line("Emergency contacts:", True)
    for ct in prof["emergency_contacts"][:3]:
        line(f"- {ct['name']} {ct['phone']} ({ct['relation']})")
    line("Scan QR at /emergency, or type patient code + emergency PIN (no account).", True)
    line("The emergency PIN is set in LIFEKEY and is not printed on this card.")
    if qr:
        line(qr.token[:0] + "See app/emergency QR. Token NOT printed here.")  # never print raw token on a printable card? print scan URL path only
        line("/emergency?token=<scan-in-app>")
    line(prof["connectivity_fallback"], False)
    c.showPage(); c.save()
    return Response(content=buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=lifekey-emergency-card.pdf"})


@router.post("/post-event-review")
def post_event_review(session_id: str, note: str = "", principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Post-emergency audit review by patient; preserved. Nothing deleted."""
    from app.core.audit import record_audit

    patient = patient_for_user(db, principal.user)
    sess = db.get(EmergencyAccessSession, session_id)
    if not sess or sess.patient_id != patient.id:
        raise HTTPException(status_code=404, detail="Emergency session not found.")
    record_audit(db, "emergency_post_event_review", actor=principal.user, resource_type="emergency_access_session",
                 resource_id=session_id, patient_id=patient.id, metadata={"note": note})
    db.commit()
    return {"status": "reviewed", "session_id": session_id, "note": "Post-emergency review recorded in audit history. Originals preserved."}
