"""External integration adapters: ABDM/ABHA, labs, email ingestion, provenance."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_self
from app.integrations.abdm import ABDMConsentRequest, get_abdm_provider
from app.integrations.email import get_email_provider
from app.integrations.lab import get_lab_provider
from app.models import Provenance
from app.services.documents import process_document, register_document

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status")
def integration_status():
    return {
        "abdm": get_abdm_provider().status(),
        "lab": get_lab_provider().status(),
        "email": get_email_provider().status(),
    }


# ---------------- ABDM / ABHA ----------------
@router.get("/abdm/discover")
def abdm_discover(abha_id: str, purpose: str = "Clinical record exchange", principal: Principal = Depends(get_current_user)):
    return {"provider": get_abdm_provider().name, "results": get_abdm_provider().discover_records(abha_id, purpose)}


@router.post("/abdm/consent")
def abdm_consent(patient_abha_id: str, purpose: str = "Clinical record exchange", principal: Principal = Depends(get_current_user)):
    req = ABDMConsentRequest(patient_abha_id=patient_abha_id, purpose=purpose,
                             hi_types=["Prescription", "DiagnosticReport", "DischargeSummary", "OPConsultation"], date_from=None, date_to=None)
    return get_abdm_provider().request_consent(req)


@router.post("/abdm/fetch")
def abdm_fetch(consent_id: str, principal: Principal = Depends(get_current_user)):
    try:
        records = get_abdm_provider().fetch_records(consent_id)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"provider": get_abdm_provider().name, "records": [{"hi_type": r.hi_type, "source": r.source, "fhir": r.fhir_resource} for r in records]}


# ---------------- Diagnostic laboratory ----------------
@router.get("/lab/results")
def lab_results(patient_code: str, principal: Principal = Depends(get_current_user)):
    return {"provider": get_lab_provider().name, "results": [r.__dict__ for r in get_lab_provider().fetch_results(patient_code)]}


@router.post("/lab/import")
def lab_import(patient_code: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Import authorised lab results into patient memory (here: demo provider synthetic data)."""
    p = patient_for_user(db, principal.user)
    require_patient_self(db, principal, p.id)
    records = get_lab_provider().fetch_results(patient_code)
    from app.models import LaboratoryResult
    from datetime import date

    added = 0
    for r in records:
        try:
            num = float(r.value)
        except (ValueError, TypeError):
            num = None
        d = None
        if r.result_date:
            try:
                d = date.fromisoformat(r.result_date)
            except ValueError:
                d = None
        db.add(LaboratoryResult(patient_id=p.id, test_name=r.test_name, value=r.value, value_numeric=num, unit=r.unit,
                                reference_range_text=r.reference_range_text, result_date=d or date.today(),
                                verification_status="imported_from_authorised_provider"))
        added += 1
    db.commit()
    return {"imported": added, "provider": get_lab_provider().name, "note": "Synthetic demo data unless a real lab provider is configured."}


# ---------------- Email-to-LIFEKEY ----------------
@router.post("/email/import")
async def email_import(file: UploadFile = File(...), principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Local email ingestion: import an email attachment (PDF/image). No Gmail access."""
    p = patient_for_user(db, principal.user)
    require_patient_self(db, principal, p.id)
    data = await file.read()
    try:
        doc = register_document(db, patient_id=p.id, uploaded_by=principal.user, filename=file.filename or "attachment",
                                mime_type=file.content_type or "application/octet-stream", data=data, source="email",
                                source_label="Email ingestion")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()  # release the write lock before slow OCR runs
    process_document(db, doc, actor=principal.user)
    db.commit()
    return {"document_id": doc.id, "status": "processed", "note": "Imported locally; no email provider credentials used."}


@router.post("/hospital-portal/import")
async def hospital_portal_import(file: UploadFile = File(...), principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Import a document downloaded from a hospital portal. No portal scraping / auth bypass."""
    p = patient_for_user(db, principal.user)
    require_patient_self(db, principal, p.id)
    data = await file.read()
    try:
        doc = register_document(db, patient_id=p.id, uploaded_by=principal.user, filename=file.filename or "hospital-doc",
                                mime_type=file.content_type or "application/octet-stream", data=data, source="hospital_portal",
                                source_label="Hospital portal import")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()  # release the write lock before slow OCR runs
    process_document(db, doc, actor=principal.user)
    db.commit()
    return {"document_id": doc.id, "status": "processed"}


# ---------------- Provenance ----------------
@router.get("/provenance")
def list_provenance(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.core.rbac import require_patient_access

    if patient_id:
        require_patient_access(db, principal, patient_id, scope="provenance")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    rows = db.query(Provenance).filter(Provenance.patient_id == pid).order_by(Provenance.added_at.desc()).all()
    return [{"id": r.id, "source_type": r.source_type, "source_name": r.source_name, "source_document_id": r.source_document_id,
             "source_date": r.source_date.isoformat() if r.source_date else None, "extracted_at": r.extracted_at.isoformat() if r.extracted_at else None,
             "added_at": r.added_at.isoformat(), "supplied_by_label": r.supplied_by_label, "verification_status": r.verification_status,
             "confidence": r.confidence, "evidence_location": r.evidence_location, "label": r.label,
             "original_text": r.original_text, "related_event_ids": r.related_event_ids} for r in rows]
