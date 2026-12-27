"""Medical document upload + processing + review."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access, require_patient_self
from app.document_processing.storage import ALLOWED_EXTENSIONS
from app.models import ExtractedFact, MedicalDocument, User
from app.schemas import DocumentOut, ExtractedFactOut, FactReviewRequest
from app.services.documents import delete_document_cascade, process_document, register_document

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_SOURCES = {"uploaded", "email", "abdm", "lab", "hospital_portal", "doctor", "patient", "demo"}


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    source: str = Form("uploaded"),
    title: str = Form(""),
    patient_id: str | None = Form(None),
    principal: Principal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # determine target patient + authorisation
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="documents")
        target_patient_id = patient_id
    else:
        target_patient_id = patient_for_user(db, principal.user).id
        # only patients create their own by default
        require_patient_self(db, principal, target_patient_id)

    if source not in ALLOWED_SOURCES:
        raise HTTPException(status_code=400, detail=f"Invalid source. Allowed: {sorted(ALLOWED_SOURCES)}")

    data = await file.read()
    try:
        doc = register_document(
            db, patient_id=target_patient_id, uploaded_by=principal.user,
            filename=file.filename or "upload", mime_type=file.content_type or "application/octet-stream",
            data=data, source=source, title=title,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    record_audit(db, "document_uploaded", actor=principal.user, resource_type="medical_document",
                 resource_id=doc.id, patient_id=doc.patient_id, metadata={"filename": doc.original_filename, "source": source})
    # Commit the registration first so the OCR/extraction pipeline below does not
    # run inside a write transaction (keeps SQLite responsive during slow OCR).
    db.commit()

    # process pipeline (synchronous local; background jobs optional)
    process_document(db, doc, actor=principal.user)
    db.commit()
    db.refresh(doc)
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    if patient_id:
        require_patient_access(db, principal, patient_id, scope="documents")
        pid = patient_id
    else:
        pid = patient_for_user(db, principal.user).id
    return db.query(MedicalDocument).filter(MedicalDocument.patient_id == pid).order_by(MedicalDocument.created_at.desc()).all()


@router.get("/allowed-types")
def allowed_types():
    return {"extensions": sorted(ALLOWED_EXTENSIONS), "max_bytes": 25 * 1024 * 1024, "sources": sorted(ALLOWED_SOURCES)}


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_access(db, principal, doc.patient_id, scope="documents", resource_id=doc.id)
    record_audit(db, "document_viewed", actor=principal.user, resource_type="medical_document", resource_id=doc.id, patient_id=doc.patient_id)
    db.commit()
    return doc


@router.get("/{doc_id}/original")
def get_original(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return original file. Access-controlled; secure file handling; transparently decrypts at-rest encryption."""
    from fastapi import Response

    from app.document_processing.storage import read_bytes

    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_access(db, principal, doc.patient_id, scope="documents", resource_id=doc.id)
    record_audit(db, "document_original_viewed", actor=principal.user, resource_type="medical_document", resource_id=doc.id, patient_id=doc.patient_id)
    db.commit()
    data = read_bytes(doc.stored_path)
    return Response(content=data, media_type=doc.mime_type,
                    headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'})


@router.get("/{doc_id}/facts", response_model=list[ExtractedFactOut])
def get_facts(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_access(db, principal, doc.patient_id, scope="documents", resource_id=doc.id)
    facts = db.query(ExtractedFact).filter(ExtractedFact.document_id == doc.id).all()
    return facts


@router.post("/{doc_id}/facts/{fact_id}/review", response_model=ExtractedFactOut)
def review_fact(doc_id: str, fact_id: str, payload: FactReviewRequest,
                principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    fact = db.get(ExtractedFact, fact_id)
    if not fact or fact.document_id != doc_id:
        raise HTTPException(status_code=404, detail="Fact not found.")
    require_patient_access(db, principal, fact.patient_id, scope="documents", resource_id=doc_id)
    if payload.verification_status not in ("verified", "corrected", "rejected", "requires_review"):
        raise HTTPException(status_code=400, detail="Invalid verification status.")
    fact.verification_status = payload.verification_status
    if payload.correction is not None:
        fact.correction = payload.correction
    from datetime import datetime, timezone

    fact.verified_by = principal.user.id
    fact.verified_at = datetime.now(timezone.utc)
    record_audit(db, "fact_reviewed", actor=principal.user, resource_type="extracted_fact", resource_id=fact.id,
                 patient_id=fact.patient_id, metadata={"status": payload.verification_status, "note": payload.note})
    db.commit()
    db.refresh(fact)
    return fact


@router.post("/{doc_id}/verify", response_model=DocumentOut)
def verify_document(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_access(db, principal, doc.patient_id, scope="documents", resource_id=doc.id)
    doc.verification_status = "verified"
    record_audit(db, "document_verified", actor=principal.user, resource_type="medical_document", resource_id=doc.id, patient_id=doc.patient_id)
    db.commit()
    db.refresh(doc)
    return doc


@router.post("/{doc_id}/reprocess", response_model=DocumentOut)
def reprocess(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_self(db, principal, doc.patient_id)
    process_document(db, doc, actor=principal.user)
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = db.get(MedicalDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_self(db, principal, doc.patient_id)  # only patient may delete own data
    from app.document_processing.storage import delete_stored

    stored_path = doc.stored_path
    record_audit(db, "document_deleted", actor=principal.user, resource_type="medical_document", resource_id=doc.id, patient_id=doc.patient_id)
    delete_document_cascade(db, doc)
    db.commit()
    delete_stored(stored_path)
    return None

