"""FHIR-compatible (R4-style) structures for interoperability.

NOT certified FHIR. Produces FHIR-shaped resources for exchange; used by the
ABDM adapter and export. No fabricated clinical content.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Allergy, Consultation, LaboratoryResult, MedicalCondition, MedicalDocument, Medication, PatientProfile

FHIR_VERSION = "4.0.1"


def patient_resource(p: PatientProfile) -> dict:
    return {
        "resourceType": "Patient",
        "id": p.id,
        "identifier": [{"system": "urn:lifekey:patient", "value": p.patient_code}],
        "name": [{"family": p.last_name, "given": [p.first_name]}],
        "gender": (p.gender or "unknown").lower(),
        "birthDate": p.date_of_birth.isoformat() if p.date_of_birth else None,
        "telecom": ([{"system": "phone", "value": p.phone}] if p.phone else []) + ([{"system": "email", "value": p.email}] if p.email else []),
    }


def condition_resource(c: MedicalCondition) -> dict:
    return {
        "resourceType": "Condition",
        "id": c.id,
        "subject": {"reference": f"Patient/{c.patient_id}"},
        "code": {"text": c.name},
        "clinicalStatus": {"coding": [{"code": "active" if c.status in ("active", "documented") else "inactive"}]},
        "onsetDateTime": c.onset_date.isoformat() if c.onset_date else None,
        "recordedDate": c.created_at.date().isoformat() if c.created_at else None,
    }


def allergy_resource(a: Allergy) -> dict:
    return {
        "resourceType": "AllergyIntolerance",
        "id": a.id,
        "patient": {"reference": f"Patient/{a.patient_id}"},
        "code": {"text": a.allergen},
        "reaction": ([{"manifestation": [{"text": a.reaction}]}] if a.reaction else []),
        "criticality": {"high": "high", "severe": "high"}.get((a.severity or "").lower(), "unable-to-assess"),
    }


def medication_request_resource(m: Medication) -> dict:
    return {
        "resourceType": "MedicationRequest",
        "id": m.id,
        "status": {"active": "active", "discontinued": "stopped", "completed": "completed"}.get(m.status, "unknown"),
        "intent": "order",
        "medicationCodeableConcept": {"text": m.name},
        "subject": {"reference": f"Patient/{m.patient_id}"},
        "dosageInstruction": [{"text": f"{m.dosage} {m.frequency}".strip(), "route": {"text": m.route} if m.route else None}],
    }


def observation_resource(r: LaboratoryResult) -> dict:
    return {
        "resourceType": "Observation",
        "id": r.id,
        "status": "final",
        "category": [{"coding": [{"code": "laboratory"}]}],
        "code": {"text": r.test_name},
        "subject": {"reference": f"Patient/{r.patient_id}"},
        "effectiveDateTime": r.result_date.isoformat() if r.result_date else None,
        "valueQuantity": {"value": r.value_numeric, "unit": r.unit} if r.value_numeric is not None else {"value": r.value, "unit": r.unit},
        "valueString": None if r.value_numeric is not None else r.value,
    }


def encounter_resource(c: Consultation) -> dict:
    return {
        "resourceType": "Encounter",
        "id": c.id,
        "status": "finished",
        "class": {"code": "AMB"},
        "subject": {"reference": f"Patient/{c.patient_id}"},
        "period": {"start": c.consultation_date.isoformat() if c.consultation_date else None},
        "participant": ([{"individual": {"display": c.doctor_name}}] if c.doctor_name else []),
    }


def document_reference(d: MedicalDocument) -> dict:
    return {
        "resourceType": "DocumentReference",
        "id": d.id,
        "status": "current",
        "subject": {"reference": f"Patient/{d.patient_id}"},
        "type": {"text": d.doc_type},
        "content": [{"attachment": {"title": d.original_filename, "contentType": d.mime_type}}],
        "date": d.document_date.isoformat() if d.document_date else None,
    }


def build_fhir_bundle(db: Session, patient: PatientProfile) -> dict:
    pid = patient.id
    entries = [{"resource": patient_resource(patient)}]
    entries += [{"resource": condition_resource(c)} for c in db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).all()]
    entries += [{"resource": allergy_resource(a)} for a in db.query(Allergy).filter(Allergy.patient_id == pid).all()]
    entries += [{"resource": medication_request_resource(m)} for m in db.query(Medication).filter(Medication.patient_id == pid).all()]
    entries += [{"resource": observation_resource(r)} for r in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid).all()]
    entries += [{"resource": encounter_resource(c)} for c in db.query(Consultation).filter(Consultation.patient_id == pid).all()]
    entries += [{"resource": document_reference(d)} for d in db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).all()]
    return {"resourceType": "Bundle", "type": "collection", "fhirVersion": FHIR_VERSION, "entry": entries}
