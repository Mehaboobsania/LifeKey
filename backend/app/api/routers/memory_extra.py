"""Extra longitudinal features: memory deltas/diff, life-map, data steward, consent receipts, appointment prep."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal
from app.models import (
    AccessToken,
    Conflict,
    ConsentRecord,
    ContextBrief,
    LaboratoryResult,
    MedicalDocument,
    MedicalEvent,
    Medication,
    PatientProfile,
)
from app.services.brief import generate_brief

router = APIRouter(tags=["memory"])


# ---------------- Memory deltas / diff ----------------
@router.get("/memory/deltas")
def memory_deltas(since: date | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """What changed in documented memory since a date. Documented only; no prediction."""
    pid = patient_for_user(db, principal.user).id
    since = since or (date.today() - timedelta(days=90))
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid, MedicalEvent.event_date >= since).order_by(MedicalEvent.event_date.asc().nullslast()).all()
    new_meds = db.query(Medication).filter(Medication.patient_id == pid, Medication.start_date >= since).all() if since else []
    new_labs = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid, LaboratoryResult.result_date >= since).all()
    new_docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).all()
    new_docs = [d for d in new_docs if d.created_at.date() >= since]
    conflicts = db.query(Conflict).filter(Conflict.patient_id == pid, Conflict.status == "open").all()
    return {
        "since": since.isoformat(), "documented_only": True, "no_prediction": True,
        "new_events": [_ev(e) for e in events],
        "new_medications": [{"name": m.name, "dosage": m.dosage, "status": m.status, "verification_status": m.verification_status} for m in new_meds],
        "new_lab_results": [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None, "verification_status": r.verification_status} for r in new_labs],
        "new_documents": [{"id": d.id, "title": d.title, "type": d.doc_type, "date": d.document_date.isoformat() if d.document_date else None} for d in new_docs],
        "open_conflicts": len(conflicts),
    }


@router.get("/memory/diff")
def memory_diff(start: date | None = None, to: date | None = None, alias_from: date | None = None,
                principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Documented differences between two periods. NOT a clinical change assessment."""
    pid = patient_for_user(db, principal.user).id
    to = to or date.today()
    start = start or alias_from or (to - timedelta(days=180))
    mid = start + (to - start) / 2
    def labs_in(a: date, b: date):
        return db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid, LaboratoryResult.result_date >= a, LaboratoryResult.result_date <= b).all()
    def evs_in(a: date, b: date):
        return db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid, MedicalEvent.event_date >= a, MedicalEvent.event_date <= b).all()
    return {
        "period_a": [start.isoformat(), mid.isoformat()], "period_b": [mid.isoformat(), to.isoformat()],
        "documented_only": True, "note": "Shows documented records in each period; not a clinical change assessment; verify.",
        "period_a_labs": [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None} for r in labs_in(start, mid)],
        "period_b_labs": [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None} for r in labs_in(mid, to)],
        "period_a_events": [_ev(e) for e in evs_in(start, mid)], "period_b_events": [_ev(e) for e in evs_in(mid, to)],
    }


def _ev(e: MedicalEvent) -> dict:
    return {"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None,
            "hospital": e.hospital, "location_id": e.location_id, "verification_status": e.verification_status}


@router.get("/memory/life-map")
def life_map(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = patient_for_user(db, principal.user).id
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).order_by(MedicalEvent.event_date.asc().nullslast()).all()
    years: dict[str, list] = {}
    for e in events:
        y = e.event_date.year if e.event_date else "undated"
        years.setdefault(str(y), []).append(_ev(e))
    return {"life_map": years, "note": "Documented events only; not a clinical assessment."}


# ---------------- Data steward (memory hygiene) ----------------
@router.get("/memory/steward")
def memory_steward(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = patient_for_user(db, principal.user).id
    open_conflicts = db.query(Conflict).filter(Conflict.patient_id == pid, Conflict.status == "open").count()
    unverified_docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid, MedicalDocument.verification_status == "requires_review").count()
    undated = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid, MedicalEvent.event_date.is_(None)).count()
    active_grants = db.query(ConsentRecord).filter(ConsentRecord.patient_id == pid, ConsentRecord.status == "active").count()
    stale_links = db.query(AccessToken).filter(AccessToken.patient_id == pid, AccessToken.revoked == False).count()  # noqa: E712
    nudges = []
    if open_conflicts: nudges.append(f"Resolve {open_conflicts} open conflict(s).")
    if unverified_docs: nudges.append(f"Review {unverified_docs} unverified document(s).")
    if undated: nudges.append(f"Add dates to {undated} undated event(s).")
    if active_grants: nudges.append(f"Review {active_grants} active access grant(s); revoke stale ones.")
    if stale_links: nudges.append(f"Review {stale_links} active sharing link(s); revoke expired ones.")
    return {"memory_hygiene_nudges": nudges, "note": "Documentation hygiene, NOT a clinical health assessment.",
            "open_conflicts": open_conflicts, "unverified_documents": unverified_docs, "undated_events": undated,
            "active_grants": active_grants, "active_sharing_links": stale_links}


# ---------------- Consent / access receipts ----------------
@router.get("/audit/receipts")
def access_receipts(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Downloadable access log / consent receipts."""
    pid = patient_for_user(db, principal.user).id
    grants = db.query(ConsentRecord).filter(ConsentRecord.patient_id == pid).order_by(ConsentRecord.granted_at.desc()).all()
    links = db.query(AccessToken).filter(AccessToken.patient_id == pid).order_by(AccessToken.created_at.desc()).all()
    return {
        "consent_receipts": [{"id": g.id, "grantee_user_id": g.grantee_user_id, "grantee_role": g.grantee_role, "scope": g.scope,
                              "record_ids": g.record_ids, "purpose": g.purpose, "status": g.status,
                              "granted_at": g.granted_at.isoformat(), "expires_at": g.expires_at.isoformat() if g.expires_at else None,
                              "revoked_at": g.revoked_at.isoformat() if g.revoked_at else None} for g in grants],
        "sharing_links": [{"id": l.id, "scope": l.scope, "record_ids": l.record_ids, "expires_at": l.expires_at.isoformat() if l.expires_at else None,
                           "revoked": l.revoked, "use_count": l.use_count, "max_uses": l.max_uses} for l in links],
    }


# ---------------- Appointment prep packet + question generator ----------------
class PrepRequest(BaseModel):
    appointment_title: str = "Consultation"
    questions: list[str] = []


@router.post("/briefs/prep", status_code=201)
def appointment_prep(payload: PrepRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Generate AND save an appointment-prep context brief plus suggested questions.

    The saved brief can be reviewed in Briefs, downloaded as PDF, and shared
    selectively. Nothing is diagnosed or invented: only documented records are used.
    """
    patient = patient_for_user(db, principal.user)
    title = (payload.appointment_title or "Appointment").strip()[:180] or "Appointment"
    suggested_questions = _suggest_questions(db, patient)
    all_questions = [q.strip() for q in payload.questions if q and q.strip()] + suggested_questions
    content = generate_brief(db, patient, patient_questions=all_questions)
    brief = ContextBrief(
        patient_id=patient.id,
        created_by=principal.user.id,
        title=f"Appointment prep — {title}"[:255],
        content=content,
        status="draft",
    )
    db.add(brief)
    db.commit()
    db.refresh(brief)
    return {
        "appointment_title": title,
        "prep_packet": brief.content,
        "suggested_questions": all_questions,
        "brief_id": brief.id,
        "brief_title": brief.title,
        "saved": True,
        "note": "Prepared from documented records and saved in Briefs. NOT a diagnosis. Review + select what to share. 'Not documented' != 'no'.",
    }


def _suggest_questions(db: Session, patient: PatientProfile) -> list[str]:
    qs = []
    if db.query(Conflict).filter(Conflict.patient_id == patient.id, Conflict.status == "open").count():
        qs.append("There are unresolved information conflicts in my records — can we verify them?")
    if not patient.blood_group_verified and patient.blood_group:
        qs.append("My blood group is recorded but unverified — can it be confirmed?")
    if db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient.id, MedicalDocument.verification_status == "requires_review").count():
        qs.append("Some of my documents need review — which facts are confirmed?")
    qs.append("Are there any records missing that I should add before my visit?")
    qs.append("Can you confirm which medications are current vs historical?")
    return qs

