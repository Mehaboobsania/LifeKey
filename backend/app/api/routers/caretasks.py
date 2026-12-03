"""Family/caregiver shared care tasks + medication/appointment reminders + documented safety summary."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access
from app.models import Allergy, Appointment, CareTask, Medication, PatientProfile

router = APIRouter(tags=["care"])


class CareTaskCreate(BaseModel):
    title: str
    description: str = ""
    due_date: date | None = None
    assigned_to: str | None = None


def _task(t: CareTask) -> dict:
    return {"id": t.id, "title": t.title, "description": t.description, "due_date": t.due_date.isoformat() if t.due_date else None,
            "status": t.status, "created_by": t.created_by, "assigned_to": t.assigned_to}


@router.get("/care-tasks")
def list_tasks(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="appointments")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    return [_task(t) for t in db.query(CareTask).filter(CareTask.patient_id == pid).order_by(CareTask.due_date.asc().nullslast()).all()]


@router.post("/care-tasks", status_code=201)
def add_task(payload: CareTaskCreate, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="appointments")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    t = CareTask(patient_id=pid, title=payload.title, description=payload.description, due_date=payload.due_date,
                 created_by=principal.user.id, assigned_to=payload.assigned_to)
    db.add(t); db.commit(); db.refresh(t)
    return _task(t)


@router.post("/care-tasks/{task_id}/done")
def complete_task(task_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    t = db.get(CareTask, task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found.")
    require_patient_access(db, principal, t.patient_id, scope="appointments")
    t.status = "done"; db.commit()
    return _task(t)


# ---------------- reminders (local; not clinical advice) ----------------
@router.get("/memory/reminders")
def reminders(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    pid = patient_for_user(db, principal.user).id
    today = date.today()
    appts = db.query(Appointment).filter(Appointment.patient_id == pid).all()
    upcoming = [a for a in appts if a.appointment_date and a.appointment_date.date() >= today]
    active_meds = db.query(Medication).filter(Medication.patient_id == pid, Medication.status == "active").all()
    tasks = db.query(CareTask).filter(CareTask.patient_id == pid, CareTask.status == "open").all()
    return {
        "appointment_reminders": [{"title": a.title, "date": a.appointment_date.isoformat() if a.appointment_date else None, "location": a.location} for a in upcoming[:10]],
        "active_medications": [{"name": m.name, "dosage": m.dosage, "frequency": m.frequency} for m in active_meds],
        "open_care_tasks": [_task(t) for t in tasks],
        "note": "Reminders reflect documented records; NOT medical advice; verify dosage with your clinician; not a medication-dispensing system.",
    }


# ---------------- documented safety summary (NOT clinical safety check) ----------------
@router.get("/memory/safety-summary")
def safety_summary(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Surface DOCUMENTED conflicts (allergy vs med name, dosage variance). Not a clinical safety/interaction check; no diagnosis."""
    pid = patient_for_user(db, principal.user).id
    allergies = [a.allergen.lower() for a in db.query(Allergy).filter(Allergy.patient_id == pid).all()]
    meds = db.query(Medication).filter(Medication.patient_id == pid).all()
    flags = []
    for m in meds:
        for a in allergies:
            if a and a in m.name.lower():
                flags.append({"type": "documented_allergy_name_overlap", "medication": m.name, "allergen": a,
                              "note": "Documented allergen name overlaps a medication name — review; NOT a clinical interaction check."})
    dosages: dict[str, set] = {}
    for m in meds:
        dosages.setdefault(m.name.lower(), set()).add((m.dosage or "").lower())
    for name, ds in dosages.items():
        ds.discard("")
        if len(ds) > 1:
            flags.append({"type": "documented_dosage_variance", "medication": name, "dosages": sorted(ds),
                          "note": "Documented dosages differ; not assumed discontinued; review."})
    return {"documented_flags": flags, "is_clinical_safety_check": False,
            "note": "Surfaces documented inconsistencies only; NOT a drug-interaction/clinical safety check; NOT medical advice; verify with a clinician."}
