"""Medical Memory Integrity Engine.

Separate validation subsystem. Detects duplicates, conflicts, inconsistencies.
NEVER silently overwrites historical medical information. Findings go to a
Conflict Resolution Queue with both sources, confidence, and preserved originals.
"""
from __future__ import annotations

import re
from collections import defaultdict

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.models import (
    Conflict,
    LaboratoryResult,
    MedicalDocument,
    MedicalEvent,
    Medication,
)

# unit normalisation for mismatch detection
UNIT_ALIASES = {
    "mg": "mg", "milligram": "mg", "milligrams": "mg",
    "g": "g", "gram": "g", "grams": "g",
    "mcg": "mcg", "µg": "mcg", "ug": "mcg", "microgram": "mcg", "micrograms": "mcg",
    "ml": "ml", "mL": "ml", "milliliter": "ml", "millilitre": "ml",
    "l": "l", "liter": "l", "litre": "l",
    "mmol/l": "mmol/l", "mmol/L": "mmol/l", "mmoll": "mmol/l",
    "mg/dl": "mg/dl", "mg/dL": "mg/dl",
    "mg/l": "mg/l", "mg/L": "mg/l",
    "g/dl": "g/dl", "g/dL": "g/dl",
    "g/l": "g/l", "g/L": "g/l",
    "%": "%", "percent": "%",
    "iu": "iu", "IU": "iu", "units": "iu",
    "mmhg": "mmhg", "mmHg": "mmhg",
    "/µl": "/µl", "/ul": "/µl", "cells/µl": "/µl",
}


def normalize_unit(unit: str) -> str:
    return UNIT_ALIASES.get((unit or "").strip(), (unit or "").strip().lower())


def normalize_name(name: str) -> str:
    """Normalise a medication name for inconsistency checks (does not invent)."""
    n = (name or "").strip().lower()
    n = re.sub(r"\s+", " ", n)
    n = re.sub(r"\b(tablet|tab|cap|capsule|syrup|inj|injection|oral|po|tds|od|bd|daily)\b", "", n).strip()
    # strip a trailing dosage like '500 mg' / '5mg' / '10 mcg'
    n = re.sub(r"\b\d+(?:\.\d+)?\s*(mg|mcg|µg|ug|g|ml|iu|units?)\b", "", n).strip()
    return re.sub(r"\s+", " ", n)


def normalize_dosage(dosage: str) -> str:
    return re.sub(r"\s+", "", (dosage or "").lower())


def _add_conflict(db: Session, patient_id: str, conflict_type: str, description: str, *,
                  severity: str = "medium", source_a: dict | None = None, source_b: dict | None = None) -> Conflict:
    source_a = source_a or {}
    source_b = source_b or {}
    c = Conflict(
        patient_id=patient_id, conflict_type=conflict_type, description=description, severity=severity,
        status="open", requires_review=True,
        source_a_type=source_a.get("type", ""), source_a_id=source_a.get("id"),
        source_a_snapshot=source_a.get("snapshot", {}), source_a_document_id=source_a.get("document_id"),
        source_a_date=source_a.get("date"), source_a_confidence=source_a.get("confidence"),
        source_b_type=source_b.get("type", ""), source_b_id=source_b.get("id"),
        source_b_snapshot=source_b.get("snapshot", {}), source_b_document_id=source_b.get("document_id"),
        source_b_date=source_b.get("date"), source_b_confidence=source_b.get("confidence"),
    )
    db.add(c)
    db.flush()
    return c


def check_document_duplicate(db: Session, doc: MedicalDocument) -> None:
    if doc.is_duplicate and doc.duplicate_of_id:
        _add_conflict(
            db, doc.patient_id, "duplicate_document",
            f"Document '{doc.original_filename}' has identical content to an existing document.",
            severity="low",
            source_a={"type": "medical_document", "id": doc.duplicate_of_id, "document_id": doc.duplicate_of_id, "snapshot": {"note": "original"}},
            source_b={"type": "medical_document", "id": doc.id, "document_id": doc.id, "snapshot": {"filename": doc.original_filename}, "confidence": 1.0},
        )


def check_missing_date(db: Session, doc: MedicalDocument) -> None:
    if doc.document_date is None and doc.ocr_status in ("done", "needs_review"):
        _add_conflict(
            db, doc.patient_id, "missing_date",
            f"No date could be extracted from '{doc.original_filename}'. Confirm the document date.",
            severity="low",
            source_a={"type": "medical_document", "id": doc.id, "document_id": doc.id, "snapshot": {"title": doc.title}},
        )
    if doc.ocr_status == "needs_review" or (doc.ocr_confidence < 0.5):
        _add_conflict(
            db, doc.patient_id, "unreadable_information",
            f"Document '{doc.original_filename}' has low OCR confidence or unreadable content. Human review required.",
            severity="medium",
            source_a={"type": "medical_document", "id": doc.id, "document_id": doc.id, "snapshot": {}, "confidence": doc.ocr_confidence},
        )


def run_integrity_for_document(db: Session, doc: MedicalDocument, facts: list) -> None:
    pid = doc.patient_id

    # uncertain entities
    for e in facts:
        if e.confidence < 0.5:
            _add_conflict(
                db, pid, "uncertain_entity",
                f"Uncertain extraction of {e.fact_type} '{e.raw_value}' (confidence {e.confidence}).",
                severity="low",
                source_a={"type": "extracted_fact", "document_id": doc.id, "snapshot": e.value, "confidence": e.confidence},
            )

    # medication name inconsistencies across the patient's memory
    _check_medication_consistency(db, pid)
    # conflicting lab values + unit mismatches
    _check_lab_conflicts(db, pid)
    # duplicate events
    _check_duplicate_events(db, pid)
    # inconsistent dates
    _check_inconsistent_dates(db, pid)


def _check_medication_consistency(db: Session, pid: str) -> None:
    meds = db.query(Medication).filter(Medication.patient_id == pid).all()
    by_norm: dict[str, list[Medication]] = defaultdict(list)
    names = defaultdict(set)
    for m in meds:
        n = normalize_name(m.name)
        if not n:
            continue
        by_norm[n].append(m)
        names[n].add((m.name or "").strip())
    for n, group in by_norm.items():
        if len(names[n]) > 1:
            _add_conflict(
                db, pid, "medication_name_inconsistency",
                f"Medication appears with multiple spellings: {sorted(names[n])}.",
                severity="low",
                source_a={"type": "medication", "id": group[0].id, "snapshot": {"name": group[0].name}, "confidence": None},
                source_b={"type": "medication", "id": group[1].id, "snapshot": {"name": group[1].name}, "confidence": None},
            )
        # dosage inconsistency (same med, different dosage) — NOT assumed discontinued
        dosages = {normalize_dosage(m.dosage) for m in group if normalize_dosage(m.dosage)}
        if len(dosages) > 1:
            _add_conflict(
                db, pid, "dosage_inconsistency",
                f"Medication '{n}' has inconsistent dosages: {sorted(dosages)}. Review; not assumed discontinued.",
                severity="medium",
                source_a={"type": "medication", "id": group[0].id, "snapshot": {"name": group[0].name, "dosage": group[0].dosage}},
                source_b={"type": "medication", "id": group[1].id, "snapshot": {"name": group[1].name, "dosage": group[1].dosage}},
            )


def _check_lab_conflicts(db: Session, pid: str) -> None:
    results = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).all()
    by_key: dict[tuple, list[LaboratoryResult]] = defaultdict(list)
    units_by_test: dict[str, set] = defaultdict(set)
    for r in results:
        test = (r.test_name or "").strip().lower()
        units_by_test[test].add(normalize_unit(r.unit))
        key = (test, r.result_date.isoformat() if r.result_date else None)
        by_key[key].append(r)

    for test, units in units_by_test.items():
        units.discard("")
        if len(units) > 1:
            _add_conflict(
                db, pid, "unit_mismatch",
                f"Lab test '{test}' has results with inconsistent units: {sorted(units)}.",
                severity="high",
            )

    for key, group in by_key.items():
        vals = { (g.value_numeric if g.value_numeric is not None else (g.value or "").strip().lower()) for g in group }
        vals.discard("")
        if len(group) > 1 and len(vals) > 1:
            a, b = group[0], group[1]
            _add_conflict(
                db, pid, "conflicting_lab_value",
                f"Conflicting values for '{a.test_name}' on {key[1]}: {a.value} vs {b.value}.",
                severity="high",
                source_a={"type": "lab_result", "id": a.id, "document_id": a.source_document_id, "snapshot": {"value": a.value, "unit": a.unit}, "date": a.result_date, "confidence": None},
                source_b={"type": "lab_result", "id": b.id, "document_id": b.source_document_id, "snapshot": {"value": b.value, "unit": b.unit}, "date": b.result_date, "confidence": None},
            )


def _check_duplicate_events(db: Session, pid: str) -> None:
    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).all()
    seen: dict[tuple, MedicalEvent] = {}
    for e in events:
        key = (e.event_type, (e.title or "").strip().lower(), e.event_date.isoformat() if e.event_date else None)
        if key in seen:
            prev = seen[key]
            _add_conflict(
                db, pid, "duplicate_event",
                f"Possible duplicate event '{e.title}'.",
                severity="low",
                source_a={"type": "medical_event", "id": prev.id, "snapshot": {"title": prev.title}},
                source_b={"type": "medical_event", "id": e.id, "snapshot": {"title": e.title}},
            )
        else:
            seen[key] = e


def _check_inconsistent_dates(db: Session, pid: str) -> None:
    # document date vs extracted event date mismatch is flagged at extraction; here check future dates
    from datetime import date as _date

    today = _date.today()
    for e in db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).all():
        if e.event_date and e.event_date > today:
            _add_conflict(
                db, pid, "inconsistent_date",
                f"Event '{e.title}' has a future date {e.event_date.isoformat()}; verify.",
                severity="low", source_a={"type": "medical_event", "id": e.id, "snapshot": {"title": e.title, "date": e.event_date.isoformat()}},
            )


def resolve_conflict(db: Session, conflict: Conflict, *, resolution_type: str, note: str,
                     chosen_value: dict | None, resolved_by_id: str | None) -> None:
    """Record a resolution WITHOUT deleting original data."""
    from app.models import ConflictResolution

    preserved = {
        "source_a": {"type": conflict.source_a_type, "id": conflict.source_a_id, "snapshot": conflict.source_a_snapshot},
        "source_b": {"type": conflict.source_b_type, "id": conflict.source_b_id, "snapshot": conflict.source_b_snapshot},
    }
    res = ConflictResolution(
        conflict_id=conflict.id, resolution_type=resolution_type, resolution_note=note,
        chosen_value=chosen_value, preserved_original=preserved, resolved_by=resolved_by_id,
    )
    db.add(res)
    conflict.status = "dismissed" if resolution_type == "dismissed" else "resolved"
    db.flush()
    record_audit(db, "conflict_resolved", resource_type="conflict", resource_id=conflict.id,
                 patient_id=conflict.patient_id, metadata={"resolution_type": resolution_type, "note": note})
