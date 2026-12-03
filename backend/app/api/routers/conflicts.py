"""Medical Memory Integrity Engine: conflict resolution queue."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access
from app.models import Conflict, MedicalDocument
from app.schemas import ConflictOut, ConflictResolveRequest
from app.services.integrity import resolve_conflict

router = APIRouter(prefix="/conflicts", tags=["integrity"])


@router.get("", response_model=list[ConflictOut])
def list_conflicts(status: str | None = None, patient_id: str | None = None,
                   principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="conflicts")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    q = db.query(Conflict).filter(Conflict.patient_id == pid)
    if status:
        q = q.filter(Conflict.status == status)
    return q.order_by(Conflict.detected_at.desc()).all()


@router.get("/{conflict_id}", response_model=ConflictOut)
def get_conflict(conflict_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Conflict, conflict_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conflict not found.")
    require_patient_access(db, principal, c.patient_id, scope="conflicts")
    return c


@router.get("/{conflict_id}/sources")
def conflict_sources(conflict_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Show both source documents for a conflict."""
    c = db.get(Conflict, conflict_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conflict not found.")
    require_patient_access(db, principal, c.patient_id, scope="conflicts")
    def _doc(doc_id):
        if not doc_id:
            return None
        d = db.get(MedicalDocument, doc_id)
        return {"id": d.id, "title": d.title, "original_filename": d.original_filename, "doc_type": d.doc_type,
                "document_date": d.document_date.isoformat() if d.document_date else None,
                "ocr_confidence": d.ocr_confidence, "verification_status": d.verification_status} if d else None
    return {"conflict": ConflictOut.model_validate(c), "source_a_document": _doc(c.source_a_document_id), "source_b_document": _doc(c.source_b_document_id)}


@router.post("/{conflict_id}/resolve", response_model=ConflictOut)
def resolve(conflict_id: str, payload: ConflictResolveRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Conflict, conflict_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conflict not found.")
    require_patient_access(db, principal, c.patient_id, scope="conflicts")
    if payload.resolution_type not in ("confirm_a", "confirm_b", "corrected", "dismissed", "merged"):
        raise HTTPException(status_code=400, detail="Invalid resolution type.")
    resolve_conflict(db, c, resolution_type=payload.resolution_type, note=payload.resolution_note,
                     chosen_value=payload.chosen_value, resolved_by_id=principal.user.id)
    db.commit(); db.refresh(c)
    return c
