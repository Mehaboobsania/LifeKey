"""Medical Memory Completeness Index + historical comparisons."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access
from app.models import LaboratoryResult, PatientProfile
from app.services.completeness import compute_completeness

router = APIRouter(tags=["analytics"])


@router.get("/completeness")
def completeness(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="timeline")
        p = db.get(PatientProfile, patient_id)
    else:
        p = patient_for_user(db, principal.user)
    return compute_completeness(db, p)


@router.get("/lab-history/{test_name}")
def lab_history(test_name: str, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Historical comparison of documented results with clear units, dates, source links. Not a prediction."""
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="labs")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    rows = (db.query(LaboratoryResult)
            .filter(LaboratoryResult.patient_id == pid, LaboratoryResult.test_name.ilike(f"%{test_name}%"))
            .order_by(LaboratoryResult.result_date.asc().nullslast()).all())
    series = [{"value": r.value, "value_numeric": r.value_numeric, "unit": r.unit, "date": r.result_date.isoformat() if r.result_date else None,
               "verification_status": r.verification_status, "source_document_id": r.source_document_id,
               "reference_range_text": r.reference_range_text} for r in rows]
    return {"test_name": test_name, "note": "Documented results only; units + dates shown; no clinical prediction; 'not documented' != 'no result'.",
            "series": series}
