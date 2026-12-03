"""Medical data export endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.rbac import Principal
from app.services import export as export_service

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/json")
def export_json(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    data = export_service.export_json(db, p)
    record_audit(db, "data_exported", actor=principal.user, resource_type="export", patient_id=p.id, metadata={"format": "json"})
    db.commit()
    return data


@router.get("/csv")
def export_csv(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    csv_text = export_service.export_csv_events(db, p)
    record_audit(db, "data_exported", actor=principal.user, resource_type="export", patient_id=p.id, metadata={"format": "csv"})
    db.commit()
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=lifekey-timeline.csv"})


@router.get("/fhir")
def export_fhir(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    bundle = export_service.export_fhir(db, p)
    record_audit(db, "data_exported", actor=principal.user, resource_type="export", patient_id=p.id, metadata={"format": "fhir"})
    db.commit()
    return bundle


@router.get("/pdf")
def export_pdf(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    p = patient_for_user(db, principal.user)
    pdf = export_service.export_pdf_summary(db, p)
    record_audit(db, "data_exported", actor=principal.user, resource_type="export", patient_id=p.id, metadata={"format": "pdf"})
    db.commit()
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=lifekey-summary.pdf"})


@router.post("/deletion-request")
def request_deletion(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Data retention & deletion mechanism (patient-initiated; logged)."""
    p = patient_for_user(db, principal.user)
    record_audit(db, "data_deletion_requested", actor=principal.user, resource_type="patient", resource_id=p.id, patient_id=p.id)
    db.commit()
    return {"status": "deletion_requested", "note": "Your request is logged for review. In this local build, data persists until you delete records individually."}
