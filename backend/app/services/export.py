"""Medical data export: JSON, CSV, FHIR bundle, downloadable PDF summary."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.integrations.fhir import build_fhir_bundle
from app.models import (
    Allergy,
    Consultation,
    LaboratoryResult,
    MedicalCondition,
    MedicalDocument,
    MedicalEvent,
    Medication,
    PatientProfile,
    Prescription,
)


def _events(db: Session, pid: str) -> list[dict]:
    rows = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid).order_by(MedicalEvent.event_date.asc().nullslast()).all()
    return [{"type": e.event_type, "title": e.title, "description": e.description,
             "date": e.event_date.isoformat() if e.event_date else None,
             "provider": e.provider, "hospital": e.hospital, "verification_status": e.verification_status,
             "source_type": e.source_type, "source_document_id": e.source_document_id} for e in rows]


def export_json(db: Session, patient: PatientProfile) -> dict:
    pid = patient.id
    return {
        "format": "lifekey-export-v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "patient": {
            "patient_code": patient.patient_code, "first_name": patient.first_name, "last_name": patient.last_name,
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "blood_group": patient.blood_group, "blood_group_verified": patient.blood_group_verified,
            "emergency_contact": {"name": patient.emergency_contact_name, "phone": patient.emergency_contact_phone, "relation": patient.emergency_contact_relation},
        },
        "allergies": [{"allergen": a.allergen, "reaction": a.reaction, "severity": a.severity, "verification_status": a.verification_status}
                      for a in db.query(Allergy).filter(Allergy.patient_id == pid).all()],
        "conditions": [{"name": c.name, "status": c.status, "verification_status": c.verification_status}
                       for c in db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).all()],
        "medications": [{"name": m.name, "dosage": m.dosage, "frequency": m.frequency, "route": m.route, "status": m.status, "verification_status": m.verification_status}
                        for m in db.query(Medication).filter(Medication.patient_id == pid).all()],
        "prescriptions": [{"medication": p.medication_name, "dosage": p.dosage, "frequency": p.frequency, "date": p.prescribed_date.isoformat() if p.prescribed_date else None, "doctor": p.doctor_name}
                          for p in db.query(Prescription).filter(Prescription.patient_id == pid).all()],
        "lab_results": [{"test": r.test_name, "value": r.value, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None, "verification_status": r.verification_status}
                        for r in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).all()],
        "consultations": [{"date": c.consultation_date.isoformat() if c.consultation_date else None, "doctor": c.doctor_name, "notes": c.notes}
                          for c in db.query(Consultation).filter(Consultation.patient_id == pid).all()],
        "events": _events(db, pid),
        "documents": [{"id": d.id, "title": d.title, "type": d.doc_type, "original_filename": d.original_filename, "date": d.document_date.isoformat() if d.document_date else None, "verification_status": d.verification_status}
                      for d in db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).all()],
        "note": "Synthetic or personal data exported by the patient. Not a clinical record.",
    }


def export_csv_events(db: Session, patient: PatientProfile) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["type", "title", "date", "provider", "hospital", "verification_status", "source_type"])
    for e in _events(db, patient.id):
        w.writerow([e["type"], e["title"], e["date"], e["provider"], e["hospital"], e["verification_status"], e["source_type"]])
    return out.getvalue()


def export_fhir(db: Session, patient: PatientProfile) -> dict:
    return build_fhir_bundle(db, patient)


def export_pdf_summary(db: Session, patient: PatientProfile) -> bytes:
    """Downloadable PDF medical summary via reportlab."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    data = export_json(db, patient)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 20 * mm

    def line(text: str, size: int = 10, bold: bool = False, gap: float = 5.0):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        for chunk in _wrap(text, 100):
            if y < 20 * mm:
                c.showPage(); y = height - 20 * mm
                c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
            c.drawString(20 * mm, y, chunk)
            y -= gap + 1
        y -= 1

    line("LIFEKEY — Medical Summary", 16, True, 8)
    line(f"Patient: {data['patient']['first_name']} {data['patient']['last_name']}  ({data['patient']['patient_code']})", 11, True)
    line(f"DOB: {data['patient']['date_of_birth'] or 'not documented'}   Blood group: {data['patient']['blood_group'] or 'not documented'}"
         + (" (verified)" if data['patient']['blood_group_verified'] else " (unverified)"))
    line(f"Exported: {data['exported_at']}", 9)
    line("NOT a diagnosis. 'Not documented' is not 'does not exist'. Discuss with a clinician.", 8)
    y -= 4

    line("Allergies", 12, True, 6)
    if data["allergies"]:
        for a in data["allergies"]:
            line(f"- {a['allergen']} {a['reaction']} ({a['severity']}) [{a['verification_status']}]")
    else:
        line("- Not documented")
    y -= 3

    line("Conditions", 12, True, 6)
    for cnd in data["conditions"] or []:
        line(f"- {cnd['name']} ({cnd['status']}) [{cnd['verification_status']}]")
    if not data["conditions"]:
        line("- Not documented")
    y -= 3

    line("Current/recent medications", 12, True, 6)
    for m in data["medications"] or []:
        line(f"- {m['name']} {m['dosage']} {m['frequency']} [{m['status']}/{m['verification_status']}]")
    if not data["medications"]:
        line("- Not documented")
    y -= 3

    line("Recent laboratory results", 12, True, 6)
    for r in (data["lab_results"] or [])[:15]:
        line(f"- {r['test']}: {r['value']} {r['unit']} on {r['date'] or 'n/a'} [{r['verification_status']}]")
    if not data["lab_results"]:
        line("- Not documented")
    y -= 3

    line("Timeline (documented events)", 12, True, 6)
    for e in data["events"][:40]:
        line(f"- {e['date'] or 'n/a'} [{e['type']}] {e['title']} [{e['verification_status']}]", 9, gap=4)

    c.showPage()
    c.save()
    return buf.getvalue()


def _wrap(text: str, width: int) -> list[str]:
    words = str(text).split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines or [""]
