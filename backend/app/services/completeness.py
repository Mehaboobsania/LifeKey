"""Medical Memory Completeness Index.

Evaluates DOCUMENTATION coverage, NOT clinical health. Never a health score.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    Allergy,
    Conflict,
    LaboratoryResult,
    MedicalCondition,
    MedicalDocument,
    MedicalEvent,
    Medication,
    PatientProfile,
)

CATEGORIES = [
    "identity", "allergies", "medications", "conditions", "lab_results",
    "consultations", "surgeries", "hospitalizations", "documents", "emergency_info",
    "immunizations", "family_history",
]


def compute_completeness(db: Session, patient: PatientProfile) -> dict:
    pid = patient.id
    docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).count()
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).all()
    meds = db.query(Medication).filter(Medication.patient_id == pid).count()
    conds = db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).count()
    labs = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).count()
    allergies = db.query(Allergy).filter(Allergy.patient_id == pid).count()
    event_types = {e.event_type for e in events}

    checks = {
        "identity": bool(patient.first_name and patient.last_name and patient.date_of_birth),
        "allergies": allergies > 0 or bool((patient.preferences or {}).get("no_known_allergies")),
        "medications": meds > 0,
        "conditions": conds > 0,
        "lab_results": labs > 0,
        "consultations": ("consultation" in event_types) or any(e.event_type == "consultation" for e in events),
        "surgeries": "surgery" in event_types or bool((patient.preferences or {}).get("no_surgeries")),
        "hospitalizations": "hospitalization" in event_types or bool((patient.preferences or {}).get("no_hospitalizations")),
        "documents": docs > 0,
        "emergency_info": bool(patient.emergency_contact_name and patient.emergency_contact_phone),
        "immunizations": "immunization" in event_types or bool((patient.preferences or {}).get("no_immunizations")),
        "family_history": bool((patient.preferences or {}).get("family_history")),
    }

    available = sum(1 for v in checks.values() if v)
    total = len(checks)
    index = round(100.0 * available / total, 1)

    missing = [k for k, v in checks.items() if not v]

    # timeline gaps: years between earliest and latest event with no events
    dated = sorted([e.event_date for e in events if e.event_date])
    gaps = _timeline_gaps(dated)

    open_conflicts = db.query(Conflict).filter(Conflict.patient_id == pid, Conflict.status == "open").count()
    unverified = sum(1 for e in events if e.verification_status in ("requires_review", "patient_reported", "extracted_from_document"))
    unverified += db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid, MedicalDocument.verification_status == "requires_review").count()

    # source coverage
    source_types = {e.source_type for e in events}
    doc_sources = {d.source for d in db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).all()}

    return {
        "is_clinical_health_score": False,
        "note": "Measures documentation coverage, NOT a person's health status.",
        "completeness_index": index,
        "available_records": {
            "documents": docs, "events": len(events), "medications": meds,
            "conditions": conds, "lab_results": labs, "allergies": allergies,
        },
        "category_coverage": checks,
        "missing_categories": missing,
        "timeline_gaps": gaps,
        "unresolved_conflicts": open_conflicts,
        "unverified_information": unverified,
        "source_coverage": {"event_source_types": sorted(source_types), "document_sources": sorted(doc_sources)},
        "date_coverage": {
            "earliest_event": dated[0].isoformat() if dated else None,
            "latest_event": dated[-1].isoformat() if dated else None,
            "events_without_dates": sum(1 for e in events if not e.event_date),
        },
    }


def _timeline_gaps(dated: list[date]) -> list[dict]:
    gaps = []
    for a, b in zip(dated, dated[1:]):
        days = (b - a).days
        if days > 365:
            gaps.append({"from": a.isoformat(), "to": b.isoformat(), "days": days})
    return gaps
