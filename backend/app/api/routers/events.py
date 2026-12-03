"""Longitudinal medical memory: timeline events, conditions, allergies, meds, labs, episodes, appointments, graph."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access, require_patient_self
from app.models import (
    Allergy,
    Appointment,
    KnowledgeGraphEdge,
    LaboratoryResult,
    MedicalCondition,
    MedicalEpisode,
    MedicalEvent,
    Medication,
    Prescription,
)
from app.schemas import MedicalEventCreate, MedicalEventOut
from app.services.memory import add_event

router = APIRouter(tags=["memory"])


def _pid(db: Session, principal: Principal, patient_id: str | None, scope: str) -> str:
    if patient_id:
        require_patient_access(db, principal, patient_id, scope=scope)
        return patient_id
    pid = patient_for_user(db, principal.user).id
    return pid


# ---------------- Timeline ----------------
@router.get("/timeline", response_model=list[MedicalEventOut])
def timeline(patient_id: str | None = None, event_type: str | None = None, start: date | None = None, end: date | None = None,
             principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "timeline")
    q = db.query(MedicalEvent).filter(MedicalEvent.patient_id == pid)
    if event_type:
        q = q.filter(MedicalEvent.event_type == event_type)
    if start:
        q = q.filter(MedicalEvent.event_date >= start)
    if end:
        q = q.filter(MedicalEvent.event_date <= end)
    events = q.order_by(MedicalEvent.event_date.asc().nullslast(), MedicalEvent.created_at.asc()).all()
    return events


@router.post("/events", response_model=MedicalEventOut, status_code=201)
def create_event(payload: MedicalEventCreate, patient_id: str | None = None,
                 principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "timeline")
    # source attribution
    if principal.role == "doctor":
        source_type = payload.source_type if payload.source_type != "patient_reported" else "doctor_added"
    elif principal.role in ("family_member", "caregiver"):
        source_type = "caregiver_reported"
    else:
        source_type = payload.source_type or "patient_reported"
    evt = add_event(
        db, pid, event_type=payload.event_type, title=payload.title, description=payload.description,
        event_date=payload.event_date, end_date=payload.end_date, provider=payload.provider, hospital=payload.hospital,
        verification_status="doctor_added" if principal.role == "doctor" else source_type,
        source_type=source_type, created_by=principal.user.id, location_id=payload.location_id,
    )
    # label patient-reported clearly; never auto provider-verified
    record_audit(db, "event_created", actor=principal.user, resource_type="medical_event", resource_id=evt.id, patient_id=pid)
    db.commit()
    db.refresh(evt)
    return evt


@router.put("/events/{event_id}", response_model=MedicalEventOut)
def update_event(event_id: str, payload: MedicalEventCreate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    evt = db.get(MedicalEvent, event_id)
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found.")
    require_patient_access(db, principal, evt.patient_id, scope="timeline", resource_id=evt.id)
    for k in ("event_type", "title", "description", "event_date", "end_date", "provider", "hospital"):
        setattr(evt, k, getattr(payload, k))
    record_audit(db, "event_updated", actor=principal.user, resource_type="medical_event", resource_id=evt.id, patient_id=evt.patient_id)
    db.commit(); db.refresh(evt)
    return evt


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    evt = db.get(MedicalEvent, event_id)
    if not evt:
        raise HTTPException(status_code=404, detail="Event not found.")
    require_patient_self(db, principal, evt.patient_id)
    record_audit(db, "event_deleted", actor=principal.user, resource_type="medical_event", resource_id=evt.id, patient_id=evt.patient_id)
    db.delete(evt); db.commit()
    return None


# ---------------- Conditions ----------------
class ConditionCreate(BaseModel):
    name: str
    status: str = "documented"
    onset_date: date | None = None
    notes: str = ""

@router.get("/conditions")
def list_conditions(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "conditions")
    return db.query(MedicalCondition).filter(MedicalCondition.patient_id == pid).all()

@router.post("/conditions", status_code=201)
def add_condition(payload: ConditionCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "conditions")
    c = MedicalCondition(patient_id=pid, name=payload.name, status=payload.status, onset_date=payload.onset_date,
                         notes=payload.notes, verification_status="doctor_added" if principal.role == "doctor" else "patient_reported")
    db.add(c); db.commit(); db.refresh(c)
    return c


# ---------------- Allergies ----------------
class AllergyCreate(BaseModel):
    allergen: str
    reaction: str = ""
    severity: str = "unknown"

@router.get("/allergies")
def list_allergies(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "allergies")
    return db.query(Allergy).filter(Allergy.patient_id == pid).all()

@router.post("/allergies", status_code=201)
def add_allergy(payload: AllergyCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "allergies")
    a = Allergy(patient_id=pid, allergen=payload.allergen, reaction=payload.reaction, severity=payload.severity,
                verification_status="doctor_added" if principal.role == "doctor" else "patient_reported")
    db.add(a); db.commit(); db.refresh(a)
    return a


# ---------------- Medications ----------------
class MedicationCreate(BaseModel):
    name: str
    generic_name: str = ""
    dosage: str = ""
    frequency: str = ""
    route: str = ""
    start_date: date | None = None
    end_date: date | None = None
    status: str = "unknown"
    notes: str = ""

@router.get("/medications")
def list_medications(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "medications")
    return db.query(Medication).filter(Medication.patient_id == pid).all()

@router.post("/medications", status_code=201)
def add_medication(payload: MedicationCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "medications")
    m = Medication(patient_id=pid, **payload.model_dump(), verification_status="doctor_added" if principal.role == "doctor" else "patient_reported")
    db.add(m); db.commit(); db.refresh(m)
    return m


# ---------------- Prescriptions ----------------
class PrescriptionCreate(BaseModel):
    medication_name: str
    dosage: str = ""
    frequency: str = ""
    duration: str = ""
    instructions: str = ""
    doctor_name: str = ""
    hospital: str = ""
    prescribed_date: date | None = None

@router.get("/prescriptions")
def list_prescriptions(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "medications")
    return db.query(Prescription).filter(Prescription.patient_id == pid).all()

@router.post("/prescriptions", status_code=201)
def add_prescription(payload: PrescriptionCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "medications")
    rx = Prescription(patient_id=pid, **payload.model_dump(), created_by=principal.user.id,
                      verification_status="doctor_added" if principal.role == "doctor" else "patient_reported")
    db.add(rx); db.commit(); db.refresh(rx)
    record_audit(db, "prescription_added", actor=principal.user, resource_type="prescription", resource_id=rx.id, patient_id=pid)
    db.commit()
    return rx


# ---------------- Laboratory results ----------------
class LabResultCreate(BaseModel):
    test_name: str
    value: str
    unit: str = ""
    reference_range_text: str = ""
    result_date: date | None = None

@router.get("/lab-results")
def list_labs(patient_id: str | None = None, test_name: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "labs")
    q = db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == pid)
    if test_name:
        q = q.filter(LaboratoryResult.test_name.ilike(f"%{test_name}%"))
    return q.order_by(LaboratoryResult.result_date.asc().nullslast()).all()

@router.post("/lab-results", status_code=201)
def add_lab(payload: LabResultCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "labs")
    try:
        num = float(str(payload.value).replace("<", "").replace(">", "").strip())
    except (ValueError, TypeError):
        num = None
    r = LaboratoryResult(patient_id=pid, test_name=payload.test_name, value=payload.value, value_numeric=num, unit=payload.unit,
                         reference_range_text=payload.reference_range_text, result_date=payload.result_date,
                         verification_status="doctor_added" if principal.role == "doctor" else "patient_reported")
    db.add(r); db.commit(); db.refresh(r)
    return r


# ---------------- Episodes ----------------
class EpisodeCreate(BaseModel):
    name: str
    description: str = ""
    start_date: date | None = None
    end_date: date | None = None

@router.get("/episodes")
def list_episodes(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "timeline")
    return db.query(MedicalEpisode).filter(MedicalEpisode.patient_id == pid).all()

@router.post("/episodes", status_code=201)
def add_episode(payload: EpisodeCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "timeline")
    e = MedicalEpisode(patient_id=pid, **payload.model_dump())
    db.add(e); db.commit(); db.refresh(e)
    return e


# ---------------- Appointments ----------------
class AppointmentCreate(BaseModel):
    title: str
    appointment_date: str | None = None
    location: str = ""
    provider: str = ""
    notes: str = ""

@router.get("/appointments")
def list_appointments(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "appointments")
    return db.query(Appointment).filter(Appointment.patient_id == pid).order_by(Appointment.appointment_date.asc().nullslast()).all()

@router.post("/appointments", status_code=201)
def add_appointment(payload: AppointmentCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    from datetime import datetime

    pid = _pid(db, principal, patient_id, "appointments")
    appt_dt = None
    if payload.appointment_date:
        try:
            appt_dt = datetime.fromisoformat(payload.appointment_date)
        except ValueError:
            appt_dt = None
    a = Appointment(patient_id=pid, title=payload.title, appointment_date=appt_dt, location=payload.location,
                    provider=payload.provider, notes=payload.notes, created_by=principal.user.id)
    db.add(a); db.commit(); db.refresh(a)
    return a


# ---------------- Knowledge graph ----------------
@router.get("/graph")
def knowledge_graph(patient_id: str | None = None, source_id: str | None = None, node_type: str | None = None,
                    principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = _pid(db, principal, patient_id, "timeline")
    q = db.query(KnowledgeGraphEdge).filter(KnowledgeGraphEdge.patient_id == pid)
    if source_id:
        q = q.filter(KnowledgeGraphEdge.source_id == source_id)
    if node_type:
        q = q.filter((KnowledgeGraphEdge.source_type == node_type) | (KnowledgeGraphEdge.target_type == node_type))
    edges = q.all()
    return {"nodes_hint": "node ids reference typed entities", "edges": [
        {"source_type": e.source_type, "source_id": e.source_id, "target_type": e.target_type, "target_id": e.target_id,
         "relationship": e.relationship, "confidence": e.confidence, "ai_inferred": e.ai_inferred,
         "verification_status": e.verification_status, "source_date": e.source_date.isoformat() if e.source_date else None,
         "source_document_id": e.source_document_id, "evidence": e.evidence} for e in edges]}

