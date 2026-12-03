"""Medical data provenance."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.models import Provenance, User


def create_provenance(
    db: Session,
    patient_id: str,
    *,
    source_type: str,
    source_name: str = "",
    source_document_id: str | None = None,
    source_date: date | None = None,
    extracted_at: datetime | None = None,
    supplied_by: User | None = None,
    supplied_by_label: str = "",
    verified_by: User | None = None,
    verification_status: str = "requires_review",
    confidence: float = 0.0,
    evidence_location: str = "",
    original_text: str = "",
    label: str = "requires_review",
    related_event_ids: list[str] | None = None,
) -> Provenance:
    prov = Provenance(
        patient_id=patient_id,
        source_type=source_type,
        source_name=source_name,
        source_document_id=source_document_id,
        source_date=source_date,
        extracted_at=extracted_at or datetime.now(timezone.utc),
        supplied_by=supplied_by.id if supplied_by else None,
        supplied_by_label=supplied_by_label or (supplied_by.full_name if supplied_by else ""),
        verified_by=verified_by.id if verified_by else None,
        verification_status=verification_status,
        confidence=confidence,
        evidence_location=evidence_location,
        original_text=original_text,
        label=label,
        related_event_ids=related_event_ids or [],
    )
    db.add(prov)
    db.flush()
    return prov
