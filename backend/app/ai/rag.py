"""Retrieval-Augmented Generation over a patient's authorised medical memory.

Semantic (local hashing embeddings / optional OpenAI) + keyword search. Answers
are grounded in retrieved evidence with citations. A deterministic local
fallback synthesises answers WITHOUT any generative model, so it works offline.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.ai.embeddings import cosine, embed
from app.core.config import settings
from app.models import (
    Allergy,
    Consultation,
    ConsultationSummary,
    LaboratoryResult,
    MedicalCondition,
    MedicalDocument,
    MedicalEvent,
    Medication,
    Prescription,
)

NOT_MEDICAL_ADVICE = (
    "LIFEKEY provides information from your own records only. It is not medical advice, "
    "diagnosis, or a substitute for a qualified clinician. 'Not documented' does not mean "
    "'does not exist'."
)


@dataclass
class RetrievedChunk:
    text: str
    document_id: str | None
    document_title: str
    page: int | None
    source_date: str | None
    verification_status: str
    source_type: str
    score: float = 0.0


def _keyword_score(query: str, text: str) -> float:
    q = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not q:
        return 0.0
    t = set(re.findall(r"[a-z0-9]+", text.lower()))
    if not t:
        return 0.0
    overlap = len(q & t)
    return overlap / len(q)


def build_corpus(db: Session, patient_id: str) -> list[RetrievedChunk]:
    """Assemble retrievable evidence chunks from the patient's authorised memory."""
    chunks: list[RetrievedChunk] = []

    docs = db.query(MedicalDocument).filter(MedicalDocument.patient_id == patient_id).all()
    doc_titles = {d.id: d.title or d.original_filename for d in docs}
    for d in docs:
        if d.ocr_text:
            # split into ~1000-char chunks
            text = d.ocr_text
            for i in range(0, len(text), 1000):
                chunks.append(RetrievedChunk(
                    text=text[i:i + 1000],
                    document_id=d.id,
                    document_title=d.title or d.original_filename,
                    page=None,
                    source_date=d.document_date.isoformat() if d.document_date else None,
                    verification_status=d.verification_status,
                    source_type="document_text",
                ))

    events = db.query(MedicalEvent).filter(MedicalEvent.patient_id == patient_id).all()
    for e in events:
        title = doc_titles.get(e.source_document_id or "", "")
        chunks.append(RetrievedChunk(
            text=f"[{e.event_type}] {e.title}. {e.description} provider={e.provider} hospital={e.hospital}",
            document_id=e.source_document_id, document_title=title,
            page=None, source_date=e.event_date.isoformat() if e.event_date else None,
            verification_status=e.verification_status, source_type="medical_event",
        ))

    for m in db.query(Medication).filter(Medication.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Medication: {m.name} {m.dosage} {m.frequency} route={m.route} status={m.status} "
                 f"start={m.start_date} end={m.end_date}. {m.notes}",
            document_id=m.source_document_id, document_title=doc_titles.get(m.source_document_id or "", ""),
            page=None, source_date=(m.start_date.isoformat() if m.start_date else None),
            verification_status=m.verification_status, source_type="medication",
        ))

    for p in db.query(Prescription).filter(Prescription.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Prescription: {p.medication_name} {p.dosage} {p.frequency} {p.duration} by {p.doctor_name} "
                 f"at {p.hospital} on {p.prescribed_date}. {p.instructions}",
            document_id=p.source_document_id, document_title=doc_titles.get(p.source_document_id or "", ""),
            page=None, source_date=p.prescribed_date.isoformat() if p.prescribed_date else None,
            verification_status=p.verification_status, source_type="prescription",
        ))

    for c in db.query(MedicalCondition).filter(MedicalCondition.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Condition: {c.name} status={c.status} onset={c.onset_date}. {c.notes}",
            document_id=c.source_document_id, document_title=doc_titles.get(c.source_document_id or "", ""),
            page=None, source_date=c.onset_date.isoformat() if c.onset_date else None,
            verification_status=c.verification_status, source_type="condition",
        ))

    for a in db.query(Allergy).filter(Allergy.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Allergy: {a.allergen} reaction={a.reaction} severity={a.severity}",
            document_id=a.source_document_id, document_title=doc_titles.get(a.source_document_id or "", ""),
            page=None, source_date=None, verification_status=a.verification_status, source_type="allergy",
        ))

    for r in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Lab result: {r.test_name} = {r.value} {r.unit} (ref {r.reference_range_text}) flag={r.flag} on {r.result_date}",
            document_id=r.source_document_id, document_title=doc_titles.get(r.source_document_id or "", ""),
            page=None, source_date=r.result_date.isoformat() if r.result_date else None,
            verification_status=r.verification_status, source_type="lab_result",
        ))

    for c in db.query(Consultation).filter(Consultation.patient_id == patient_id).all():
        chunks.append(RetrievedChunk(
            text=f"Consultation on {c.consultation_date} with {c.doctor_name} at {c.hospital}. "
                 f"Reason: {c.reason}. Notes: {c.notes}",
            document_id=None, document_title="", page=None,
            source_date=c.consultation_date.isoformat() if c.consultation_date else None,
            verification_status=c.verification_status, source_type="consultation",
        ))

    for s in db.query(ConsultationSummary).filter(ConsultationSummary.patient_id == patient_id, ConsultationSummary.status == "confirmed").all():
        chunks.append(RetrievedChunk(
            text=f"Confirmed consultation summary: {s.title}. {s.structured}",
            document_id=None, document_title="", page=None, source_date=None,
            verification_status="confirmed", source_type="consultation_summary",
        ))

    return chunks


def retrieve(db: Session, patient_id: str, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
    """Semantic + keyword hybrid retrieval over authorised memory."""
    k = top_k or settings.RAG_TOP_K
    corpus = build_corpus(db, patient_id)
    if not corpus:
        return []
    q_emb = embed(query)
    scored: list[RetrievedChunk] = []
    for ch in corpus:
        sem = cosine(q_emb, embed(ch.text))
        kw = _keyword_score(query, ch.text)
        ch.score = 0.6 * sem + 0.4 * kw
        scored.append(ch)
    scored.sort(key=lambda c: c.score, reverse=True)
    # keep any keyword matches even if semantic is weak
    top = scored[:k]
    return [c for c in top if c.score > 0.01] or scored[: min(k, len(scored))]


def build_context(chunks: list[RetrievedChunk], max_chars: int | None = None) -> str:
    max_chars = max_chars or settings.RAG_MAX_CONTEXT_CHARS
    lines = []
    used = 0
    for i, c in enumerate(chunks, start=1):
        cite = f"[{i}] source={c.source_type} doc={c.document_title or c.document_id or 'n/a'} date={c.source_date or 'n/a'} status={c.verification_status}"
        block = f"{cite}\n{c.text.strip()}"
        if used + len(block) > max_chars:
            break
        lines.append(block)
        used += len(block)
    return "\n\n".join(lines) if lines else "(no relevant evidence found in the patient's records)"


def local_synthesize(question: str, context: str) -> str:
    """Deterministic grounded answer with no generative model.

    Surfaces relevant retrieved evidence verbatim; never invents; honest when
    nothing is found; distinguishes verification status.
    """
    q = question.lower()
    if context.strip().startswith("(no relevant evidence"):
        return (
            "I could not find relevant information in your authorised medical records. "
            "This means it is **not documented**, which is different from it not existing. "
            "If you have paper records or documents not yet uploaded, you can add them. "
            + NOT_MEDICAL_ADVICE
        )

    blocks = [b.strip() for b in context.split("\n\n") if b.strip()]
    # light relevance re-rank of already-retrieved blocks
    scored = sorted(blocks, key=lambda b: _keyword_score(question, b), reverse=True)
    top = scored[:5]

    lines = []
    for b in top:
        lines.append("- " + b.replace("\n", " — "))

    header = "Based on the evidence in your authorised records (not medical advice):"
    if any(w in q for w in ["medication", "medicine", "drug", "tablet", "prescri"]):
        header = "Here is what your records show about medications/prescriptions (not medical advice; dosage is shown exactly as documented, never invented):"
    elif any(w in q for w in ["allerg", "allergic"]):
        header = "Here is what your records show about allergies (not medical advice; 'not documented' is not 'no allergy'):"
    elif any(w in q for w in ["lab", "test", "result", "blood", "report"]):
        header = "Here is what your records show about tests/results with units and dates (not medical advice):"
    elif any(w in q for w in ["missing", "incomplete", "gap"]):
        header = "Possible gaps based on what is documented (this is about documentation coverage, not your health):"

    return header + "\n" + "\n".join(lines) + "\n\nSources are cited above. " + NOT_MEDICAL_ADVICE
