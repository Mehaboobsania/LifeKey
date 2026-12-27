"""Document ingestion + processing pipeline.

Pipeline stages:
  validate -> securely store original -> OCR -> classify -> extract entities ->
  structured facts (provenance) -> timeline events -> relationships ->
  integrity (duplicate + conflict) checks -> human verification queue.

Uncertain / low-confidence extraction is NEVER silently treated as verified.
Original uploaded file is preserved.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.document_processing.classifier import classify_document
from app.document_processing.extractor import extract_medical_entities
from app.document_processing.ocr import run_ocr
from app.document_processing.storage import safe_store, sha256_bytes, validate_upload
from app.models import (
    Allergy,
    ExtractedFact,
    LaboratoryResult,
    LaboratoryTest,
    MedicalCondition,
    MedicalDocument,
    MedicalEvent,
    Medication,
    Prescription,
    User,
)
from app.services.memory import add_event, link
from app.services.provenance import create_provenance

# facts below this confidence are kept but flagged requires_review
REVIEW_THRESHOLD = 0.6

SOURCE_LABELS = {
    "uploaded": "Patient uploaded document",
    "email": "Email ingestion",
    "abdm": "Imported from authorised provider (ABDM)",
    "lab": "Diagnostic laboratory",
    "hospital_portal": "Hospital portal import",
    "doctor": "Doctor added",
    "patient": "Patient reported",
    "demo": "Synthetic demonstration record",
}


def register_document(
    db: Session,
    *,
    patient_id: str,
    uploaded_by: User | None,
    filename: str,
    mime_type: str,
    data: bytes,
    source: str = "uploaded",
    source_label: str = "",
    title: str = "",
) -> MedicalDocument:
    ok, err, sniffed = validate_upload(filename, mime_type, len(data), data)
    if not ok:
        raise ValueError(err)

    digest = sha256_bytes(data)
    stored_path, _ = safe_store(patient_id, filename, data)

    # duplicate detection (exact content hash)
    existing = (
        db.query(MedicalDocument)
        .filter(MedicalDocument.patient_id == patient_id, MedicalDocument.sha256 == digest)
        .first()
    )

    doc = MedicalDocument(
        patient_id=patient_id,
        uploaded_by=uploaded_by.id if uploaded_by else None,
        title=title or filename,
        original_filename=filename,
        stored_path=stored_path,
        mime_type=sniffed or mime_type or "application/octet-stream",
        size_bytes=len(data),
        sha256=digest,
        source=source,
        source_label=source_label or SOURCE_LABELS.get(source, source),
        is_duplicate=existing is not None,
        duplicate_of_id=existing.id if existing else None,
        processing_status="pending",
        ocr_status="pending",
        verification_status="requires_review",
    )
    db.add(doc)
    db.flush()
    return doc


def process_document(db: Session, doc: MedicalDocument, actor: User | None = None) -> MedicalDocument:
    """Run OCR + classification + extraction + integrity for a stored document."""
    from app.services.integrity import check_document_duplicate, check_missing_date, run_integrity_for_document

    # OCR runs BEFORE any database write in this unit of work so a slow local
    # OCR pass never holds the SQLite write lock (other requests would block).
    try:
        from app.document_processing.storage import read_bytes

        data = read_bytes(doc.stored_path)
    except Exception:
        data = b""

    try:
        ocr = run_ocr(data, doc.mime_type)
    except Exception:
        from app.document_processing.ocr import OCRResult

        ocr = OCRResult("", 0.0, "local_fallback", 1, True, "OCR failed.")

    doc.processing_status = "processing"
    doc.ocr_status = "processing"
    doc.ocr_text = ocr.text
    doc.ocr_engine = ocr.engine
    doc.ocr_confidence = ocr.confidence
    doc.page_count = ocr.page_count
    doc.ocr_status = "needs_review" if ocr.needs_review else "done"
    if ocr.needs_review:
        doc.ocr_status = "needs_review"

    # ---- classification ----
    dtype, cls_conf = classify_document(ocr.text, doc.original_filename)
    doc.doc_type = dtype
    doc.classification_confidence = cls_conf

    # ---- entity extraction ----
    extraction = extract_medical_entities(ocr.text)
    doc.extraction_confidence = extraction.overall_confidence
    doc.document_date = extraction.detected_date
    if extraction.detected_doctor:
        doc.source_label = doc.source_label or extraction.detected_doctor

    extracted_at = datetime.now(timezone.utc)
    facts_made: list[ExtractedFact] = []

    provenance = create_provenance(
        db, doc.patient_id,
        source_type="uploaded_document",
        source_name=doc.title or doc.original_filename,
        source_document_id=doc.id,
        source_date=doc.document_date,
        extracted_at=extracted_at,
        supplied_by=actor,
        supplied_by_label=actor.full_name if actor else doc.source_label,
        verification_status="requires_review",
        confidence=doc.extraction_confidence,
        evidence_location="document",
        original_text=ocr.text[:2000],
        label="extracted_from_uploaded_document" if doc.source in ("uploaded", "email", "hospital_portal") else "imported_from_authorised_provider",
    )

    for e in extraction.facts:
        verification = "requires_review"  # NEVER auto-verify
        fact = ExtractedFact(
            patient_id=doc.patient_id,
            document_id=doc.id,
            fact_type=e.fact_type,
            field_name=e.field_name,
            value=e.value,
            raw_value=e.raw_value,
            confidence=e.confidence,
            verification_status=verification,
            evidence_location=e.evidence_location,
            page=e.page,
            original_text=e.original_text,
            provenance_id=provenance.id,
        )
        db.add(fact)
        facts_made.append(fact)
    db.flush()

    # ---- build longitudinal memory from higher-signal facts ----
    _build_memory(db, doc, extraction, provenance, actor)

    # ---- integrity checks ----
    check_document_duplicate(db, doc)
    check_missing_date(db, doc)
    run_integrity_for_document(db, doc, extraction.facts)

    doc.processing_status = "done"
    db.flush()

    record_audit(
        db, "document_processed", actor=actor, resource_type="medical_document",
        resource_id=doc.id, patient_id=doc.patient_id,
        metadata={"doc_type": doc.doc_type, "ocr_engine": doc.ocr_engine,
                  "ocr_confidence": doc.ocr_confidence, "facts": len(facts_made)},
    )
    return doc


def delete_document_cascade(db: Session, doc: MedicalDocument) -> None:
    """Remove a document and every record derived from it, in FK-safe order.

    Facts, typed records, events, lab results, provenance, graph edges and
    conflicts are produced by the extraction pipeline and are meaningless once
    the source document is deleted. The caller commits and deletes the stored
    file afterwards so a failed DB transaction never leaves a dangling row.
    """
    from app.models import Conflict, ConflictResolution, KnowledgeGraphEdge, Provenance

    doc_id = doc.id
    derived_models = (
        (ExtractedFact, ExtractedFact.document_id),
        (MedicalEvent, MedicalEvent.source_document_id),
        (MedicalCondition, MedicalCondition.source_document_id),
        (Allergy, Allergy.source_document_id),
        (Medication, Medication.source_document_id),
        (Prescription, Prescription.source_document_id),
        (LaboratoryTest, LaboratoryTest.source_document_id),
        (LaboratoryResult, LaboratoryResult.source_document_id),
        (Provenance, Provenance.source_document_id),
    )
    derived_ids: set[str] = {doc_id}
    for model, col in derived_models:
        derived_ids.update(row[0] for row in db.query(model.id).filter(col == doc_id).all())

    conflict_rows = (
        db.query(Conflict)
        .filter(
            (Conflict.source_a_document_id == doc_id)
            | (Conflict.source_b_document_id == doc_id)
            | (Conflict.source_a_id.in_(derived_ids))
            | (Conflict.source_b_id.in_(derived_ids))
        )
        .all()
    )
    conflict_ids = [c.id for c in conflict_rows]
    if conflict_ids:
        db.query(ConflictResolution).filter(ConflictResolution.conflict_id.in_(conflict_ids)).delete(synchronize_session=False)
        db.query(Conflict).filter(Conflict.id.in_(conflict_ids)).delete(synchronize_session=False)

    db.query(KnowledgeGraphEdge).filter(
        (KnowledgeGraphEdge.source_document_id == doc_id)
        | (KnowledgeGraphEdge.source_id.in_(derived_ids))
        | (KnowledgeGraphEdge.target_id.in_(derived_ids))
    ).delete(synchronize_session=False)

    # Delete typed records before the document (FKs), and dependents (e.g.
    # prescription -> medication, lab result -> test) before their parents.
    for model, col in (
        (Prescription, Prescription.source_document_id),
        (LaboratoryResult, LaboratoryResult.source_document_id),
        (LaboratoryTest, LaboratoryTest.source_document_id),
        (Medication, Medication.source_document_id),
        (MedicalCondition, MedicalCondition.source_document_id),
        (Allergy, Allergy.source_document_id),
        (MedicalEvent, MedicalEvent.source_document_id),
        (ExtractedFact, ExtractedFact.document_id),
        (Provenance, Provenance.source_document_id),
    ):
        db.query(model).filter(col == doc_id).delete(synchronize_session=False)

    db.query(MedicalDocument).filter(MedicalDocument.duplicate_of_id == doc_id).update(
        {MedicalDocument.duplicate_of_id: None}, synchronize_session=False
    )
    db.delete(doc)
    db.flush()


def _build_memory(db: Session, doc: MedicalDocument, extraction, provenance, actor: User | None) -> None:
    """Create timeline events + typed records + knowledge-graph edges. Never auto-verifies."""
    pid = doc.patient_id
    event_date = doc.document_date or extraction.detected_date
    provider = extraction.detected_doctor or ""
    hospital = extraction.detected_hospital or ""
    verification = "requires_review"
    source_type = "extracted_from_document"

    # one document-level event
    doc_event = add_event(
        db, pid,
        event_type="consultation" if doc.doc_type == "consultation_note" else "other",
        title=f"{doc.doc_type.replace('_', ' ').title()}: {doc.title or doc.original_filename}",
        description=f"Document '{doc.original_filename}' processed. Type={doc.doc_type}.",
        event_date=event_date, provider=provider, hospital=hospital,
        verification_status=verification, source_type=source_type,
        source_document_id=doc.id, created_by=actor.id if actor else None, provenance=provenance,
    )
    link(db, pid, source_type="document", source_id=doc.id, target_type="event", target_id=doc_event.id,
         relationship="documents", source_date=event_date, source_document_id=doc.id,
         provenance_id=provenance.id, verification_status=verification)

    med_event_map = {"prescription": "prescription", "lab_report": "lab_test", "diagnostic_report": "diagnostic_test"}
    etype = med_event_map.get(doc.doc_type, "other")

    for e in extraction.facts:
        if e.fact_type == "medication":
            name = (e.value or {}).get("name", "")
            if not name:
                continue
            med = Medication(
                patient_id=pid, name=name,
                dosage=(e.value or {}).get("dosage", ""),
                frequency=(e.value or {}).get("frequency", ""),
                route=(e.value or {}).get("route", ""),
                start_date=event_date, status="unknown",
                verification_status=verification, source_document_id=doc.id, provenance_id=provenance.id,
            )
            db.add(med)
            db.flush()
            link(db, pid, source_type="medication", source_id=med.id, target_type="document", target_id=doc.id,
                 relationship="extracted_from", source_date=event_date, source_document_id=doc.id,
                 provenance_id=provenance.id, verification_status=verification)
            link(db, pid, source_type="event", source_id=doc_event.id, target_type="medication", target_id=med.id,
                 relationship="mentions", source_document_id=doc.id, provenance_id=provenance.id, verification_status=verification)
            if doc.doc_type == "prescription":
                rx = Prescription(
                    patient_id=pid, medication_id=med.id, doctor_name=provider, hospital=hospital,
                    prescribed_date=event_date, medication_name=name,
                    dosage=med.dosage, frequency=med.frequency,
                    verification_status=verification, source_document_id=doc.id,
                    provenance_id=provenance.id, created_by=actor.id if actor else None,
                )
                db.add(rx)
                db.flush()
                link(db, pid, source_type="prescription", source_id=rx.id, target_type="medication", target_id=med.id,
                     relationship="prescribes", source_date=event_date, source_document_id=doc.id,
                     provenance_id=provenance.id, verification_status=verification)

        elif e.fact_type == "lab_result":
            v = e.value or {}
            test_name = v.get("test_name", e.field_name)
            test = LaboratoryTest(patient_id=pid, name=test_name, source_document_id=doc.id)
            db.add(test)
            db.flush()
            val = v.get("value", "")
            try:
                val_num = float(str(val).replace("<", "").replace(">", "").strip())
            except (ValueError, TypeError):
                val_num = None
            ref_low = v.get("reference_range_low")
            ref_high = v.get("reference_range_high")
            try:
                ref_low = float(ref_low) if ref_low not in (None, "") else None
                ref_high = float(ref_high) if ref_high not in (None, "") else None
            except (ValueError, TypeError):
                ref_low = ref_high = None
            lab = LaboratoryResult(
                patient_id=pid, test_id=test.id, test_name=test_name, value=str(val), value_numeric=val_num,
                unit=v.get("unit", ""), reference_range_low=ref_low, reference_range_high=ref_high,
                result_date=event_date, verification_status=verification, source_document_id=doc.id,
                provenance_id=provenance.id,
            )
            db.add(lab)
            db.flush()
            lab_event = add_event(
                db, pid, event_type="lab_test", title=f"Lab: {test_name} = {val} {v.get('unit','')}".strip(),
                event_date=event_date, hospital=hospital, provider=provider,
                verification_status=verification, source_type=source_type, source_document_id=doc.id,
                created_by=actor.id if actor else None, provenance=provenance,
            )
            link(db, pid, source_type="lab_result", source_id=lab.id, target_type="document", target_id=doc.id,
                 relationship="extracted_from", source_date=event_date, source_document_id=doc.id,
                 provenance_id=provenance.id, verification_status=verification)
            link(db, pid, source_type="lab_result", source_id=lab.id, target_type="event", target_id=lab_event.id,
                 relationship="recorded_in", source_document_id=doc.id, provenance_id=provenance.id, verification_status=verification)

        elif e.fact_type == "allergy":
            txt = (e.value or {}).get("text", e.raw_value)
            if (e.field_name or "") == "no_known_allergies":
                continue
            db.add(Allergy(patient_id=pid, allergen=txt[:255], verification_status=verification,
                           source_document_id=doc.id, provenance_id=provenance.id))
            db.flush()

        elif e.fact_type == "condition":
            name = (e.value or {}).get("name", e.raw_value)
            cond = MedicalCondition(patient_id=pid, name=name, verification_status=verification,
                                    source_document_id=doc.id, provenance_id=provenance.id, onset_date=event_date)
            db.add(cond)
            db.flush()
            link(db, pid, source_type="condition", source_id=cond.id, target_type="document", target_id=doc.id,
                 relationship="extracted_from", source_document_id=doc.id, provenance_id=provenance.id, verification_status=verification)

        elif e.fact_type == "surgery":
            add_event(db, pid, event_type="surgery", title=(e.value or {}).get("text", e.raw_value)[:512],
                      event_date=event_date, hospital=hospital, verification_status=verification,
                      source_type=source_type, source_document_id=doc.id, created_by=actor.id if actor else None,
                      provenance=provenance)

    # doc-type specific events
    if doc.doc_type == "discharge_summary":
        add_event(db, pid, event_type="hospitalization", title=f"Hospitalisation (discharge summary): {doc.title or doc.original_filename}",
                  event_date=event_date, hospital=hospital, verification_status=verification, source_type=source_type,
                  source_document_id=doc.id, created_by=actor.id if actor else None, provenance=provenance)
    elif doc.doc_type == "lab_report":
        add_event(db, pid, event_type="lab_test", title=f"Laboratory report: {doc.title or doc.original_filename}",
                  event_date=event_date, hospital=hospital, verification_status=verification, source_type=source_type,
                  source_document_id=doc.id, created_by=actor.id if actor else None, provenance=provenance)
    db.flush()
