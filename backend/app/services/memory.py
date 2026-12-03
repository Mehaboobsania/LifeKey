"""Longitudinal medical memory + knowledge graph helpers."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models import KnowledgeGraphEdge, MedicalEvent, Provenance


def add_event(
    db: Session,
    patient_id: str,
    *,
    event_type: str,
    title: str,
    description: str = "",
    event_date: date | None = None,
    end_date: date | None = None,
    provider: str = "",
    hospital: str = "",
    verification_status: str = "patient_reported",
    source_type: str = "patient_reported",
    source_document_id: str | None = None,
    created_by: str | None = None,
    provenance: Provenance | None = None,
    location_id: str | None = None,
) -> MedicalEvent:
    evt = MedicalEvent(
        patient_id=patient_id,
        event_type=event_type,
        title=title,
        description=description,
        event_date=event_date,
        end_date=end_date,
        provider=provider,
        hospital=hospital,
        verification_status=verification_status,
        source_type=source_type,
        source_document_id=source_document_id,
        created_by=created_by,
        provenance_id=provenance.id if provenance else None,
        location_id=location_id,
    )
    db.add(evt)
    db.flush()
    return evt


def link(
    db: Session,
    patient_id: str,
    *,
    source_type: str,
    source_id: str,
    target_type: str,
    target_id: str,
    relationship: str,
    evidence: str = "",
    confidence: float = 1.0,
    ai_inferred: bool = False,
    verification_status: str = "requires_review",
    source_date: date | None = None,
    source_document_id: str | None = None,
    provenance_id: str | None = None,
) -> KnowledgeGraphEdge:
    edge = KnowledgeGraphEdge(
        patient_id=patient_id,
        source_type=source_type, source_id=source_id,
        target_type=target_type, target_id=target_id,
        relationship=relationship, evidence=evidence, confidence=confidence,
        ai_inferred=ai_inferred, verification_status=verification_status,
        source_date=source_date, source_document_id=source_document_id, provenance_id=provenance_id,
    )
    db.add(edge)
    db.flush()
    return edge

