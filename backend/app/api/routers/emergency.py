"""Emergency access system endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import emergency_rate_limit, get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.ratelimit import client_ip
from app.core.rbac import Principal, active_emergency_session
from app.models import ROLE_ADMIN, ROLE_DOCTOR, ROLE_EMERGENCY, EmergencyAccessSession, PatientProfile, QRIdentity
from app.schemas import EmergencyRequestAccess, EmergencySessionOut
from app.services.emergency import build_emergency_profile, request_emergency_access, resolve_qr, revoke_emergency_session

router = APIRouter(prefix="/emergency", tags=["emergency"])

EMERGENCY_ROLES = {ROLE_EMERGENCY, ROLE_DOCTOR, ROLE_ADMIN}


@router.get("/resolve")
def resolve(token: str, request: Request, db: Session = Depends(get_db), _rl=Depends(emergency_rate_limit)):
    """Resolve a QR token to a minimal emergency identity. NO medical data. NO access granted."""
    qr = resolve_qr(db, token)
    if not qr:
        raise HTTPException(status_code=404, detail="Invalid, revoked, or expired QR token.")
    patient = db.get(PatientProfile, qr.patient_id)
    return {
        "resolved": True,
        "patient_code": patient.patient_code if patient else None,
        "message": "Emergency identity resolved. Access to medical information requires authentication and a logged emergency-access request.",
        "requires_authentication": True,
        "requires_reason": True,
        "note": "A QR scan does not prove the scanner is a doctor or grant access.",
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
    db.commit()
    return EmergencySessionOut(
        session_token=sess.token, expires_at=sess.expires_at, patient_code=patient.patient_code if patient else "",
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
    return {"session_expires_at": sess.expires_at.isoformat(), "profile": profile}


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
             "created_at": s.created_at.isoformat(), "expires_at": s.expires_at.isoformat(),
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
    line("Scan QR for time-limited access (authenticated professional + reason; logged):", True)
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
