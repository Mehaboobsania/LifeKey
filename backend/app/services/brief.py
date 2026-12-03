"""Consultation Context Brief generator."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.models import (
    Allergy,
    Conflict,
    LaboratoryResult,
    MedicalCondition,
    MedicalEvent,
    Medication,
    PatientProfile,
)


def generate_brief(db: Session, patient: PatientProfile, *, patient_questions: list[str] | None = None) -> dict:
    pid = patient.id
    today = date.today()
    two_years_ago = today - timedelta(days=365 * 2)

    def _med(m: Medication) -> dict:
        return {"name": m.name, "dosage": m.dosage, "frequency": m.frequency, "route": m.route,
                "status": m.status, "verification_status": m.verification_status,
                "start_date": m.start_date.isoformat() if m.start_date else None}

    meds = [_med(m) for m in db.query(Medication).filter(Medication.patient_id == pid).all()]
    allergies = [{"allergen": a.allergen, "reaction": a.reaction, "severity": a.severity, "verification_status": a.verification_status}
                 for a in db.query(Allergy).filter(Allergy.patient_id == pid).all()]
    conditions = [{"name": c.name, "status": c.status, "verification_status": c.verification_status}
                  for c in db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).all()]
    labs = [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None,
             "verification_status": r.verification_status}
            for r in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).order_by(LaboratoryResult.result_date.desc().nullslast()).limit(20).all()]
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).order_by(MedicalEvent.event_date.desc().nullslast()).limit(50).all()
    recent_events = [{"type": e.event_type, "title": e.title, "date": e.event_date.isoformat() if e.event_date else None,
                      "provider": e.provider, "verification_status": e.verification_status} for e in events]
    consultations = [e for e in recent_events if e["type"] == "consultation"]
    open_conflicts = db.query(Conflict).filter(Conflict.patient_id == pid, Conflict.status == "open").all()

    content = {
        "patient": {"patient_code": patient.patient_code, "name": f"{patient.first_name} {patient.last_name}".strip(),
                    "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
                    "blood_group": patient.blood_group if patient.blood_group_verified else "not verified"},
        "relevant_medical_history": conditions,
        "documented_allergies": allergies,
        "current_and_recent_medications": meds,
        "recent_laboratory_investigations": labs,
        "relevant_consultations": consultations,
        "previous_medical_events": recent_events,
        "historical_changes": _historical_changes(db, pid),
        "unresolved_conflicts": [{"type": c.conflict_type, "description": c.description} for c in open_conflicts],
        "missing_or_uncertain_information": _missing(db, patient),
        "patient_questions": patient_questions or [],
        "notes": "Draft generated from documented records. NOT a diagnosis. Review and select what to share. "
                 "'Not documented' is not 'does not exist'.",
    }
    return content


def _historical_changes(db: Session, pid: str) -> list[dict]:
    """Documented changes in lab values over time for repeated tests."""
    results = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid, LaboratoryResult.value_numeric.isnot(None)).order_by(LaboratoryResult.result_date.asc().nullslast()).all()
    by_test: dict[str, list] = {}
    for r in results:
        by_test.setdefault(r.test_name.lower(), []).append(r)
    changes = []
    for test, rs in by_test.items():
        if len(rs) >= 2:
            first, last = rs[0], rs[-1]
            changes.append({
                "test": test, "from": {"value": first.value, "unit": first.unit, "date": first.result_date.isoformat() if first.result_date else None},
                "to": {"value": last.value, "unit": last.unit, "date": last.result_date.isoformat() if last.result_date else None},
                "note": "Units shown; no clinical prediction.",
            })
    return changes


def _missing(db: Session, patient: PatientProfile) -> list[str]:
    missing = []
    if not patient.blood_group:
        missing.append("Blood group not documented.")
    if db.query(Allergy).filter(Allergy.patient_id == patient.id).count() == 0:
        missing.append("Allergy status not documented (not the same as 'no allergies').")
    if not (patient.emergency_contact_name and patient.emergency_contact_phone):
        missing.append("Emergency contact not documented.")
    open_conf = db.query(Conflict).filter(Conflict.patient_id == patient.id, Conflict.status == "open").count()
    if open_conf:
        missing.append(f"{open_conf} unresolved conflict(s).")
    return missing
