"""Multilingual consultation assistant + Consultation Memory Mode.

Live text + voice translation. Original transcript preserved separately from
translation. Speakers + turns identified. Audio capture only after explicit
consent; audio retention disabled by default. Uncertain translation flagged;
medication names/dosages never invented. Human interpreter fallback offered.
Consultation summaries require review/confirmation before permanent storage.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.models import (
    Consultation,
    ConsultationSummary,
    ConsultationTranscript,
    Translation,
    User,
)
from app.services.memory import add_event
from app.services.provenance import create_provenance
from app.speech.translation import provider_name, translate

HUMAN_INTERPRETER_FALLBACK = (
    "For critical communication (dosage, diagnosis, consent, emergency), LIFEKEY recommends "
    "a qualified human medical interpreter. Translation may be uncertain; verify key facts."
)

PATIENT_HINTS = ["i ", "i'm", "my", "me ", "pain", "fever", "since", "hurt", "symptom", "taking", "allerg"]
DOCTOR_HINTS = ["you ", "your", "prescribe", "take", "recommend", "follow", "diagnosis", "let's", "we ", "apply", "continue"]


def create_consultation(db: Session, patient_id: str, *, doctor_id: str | None, doctor_name: str, hospital: str,
                        reason: str, language: str, patient_language: str, doctor_language: str,
                        patient_consent: bool, doctor_consent: bool, created_by: User | None) -> Consultation:
    if not patient_consent or not doctor_consent:
        raise ValueError("Explicit consent from BOTH participants is required before capturing a consultation.")
    c = Consultation(
        patient_id=patient_id, doctor_id=doctor_id, doctor_name=doctor_name, hospital=hospital,
        consultation_date=date.today(), reason=reason, language=language, status="active",
        verification_status="patient_reported", created_by=created_by.id if created_by else None,
    )
    # store language config in notes-free way; keep consent in audit
    db.add(c)
    db.flush()
    record_audit(db, "consultation_started", actor=created_by, resource_type="consultation", resource_id=c.id,
                 patient_id=patient_id, metadata={"patient_language": patient_language, "doctor_language": doctor_language,
                                                  "patient_consent": patient_consent, "doctor_consent": doctor_consent,
                                                  "audio_retention": False})
    c.language = language
    # attach language config
    db.flush()
    return c


def add_turn(db: Session, consultation: Consultation, *, speaker: str, original_language: str, original_text: str,
             target_language: str, consent_confirmed: bool) -> tuple[ConsultationTranscript, Translation, str]:
    if not consent_confirmed:
        raise ValueError("Consent must be confirmed for this participant before capturing a turn.")

    # Translate BEFORE writing to the database: local neural translation can take
    # seconds on first use and must not hold the SQLite write lock meanwhile.
    result = translate(original_text, original_language, target_language)

    turn_index = db.query(ConsultationTranscript).filter(ConsultationTranscript.consultation_id == consultation.id).count()
    transcript = ConsultationTranscript(
        consultation_id=consultation.id, turn_index=turn_index, speaker=speaker,
        original_language=original_language, original_text=original_text, timestamp=datetime.now(timezone.utc),
    )
    db.add(transcript)
    db.flush()

    translation = Translation(
        transcript_id=transcript.id, target_language=target_language, translated_text=result.translated_text,
        provider=result.provider, confidence=result.confidence, uncertain=result.uncertain,
    )
    db.add(translation)
    db.flush()
    return transcript, translation, result.note


def consultation_view(db: Session, consultation: Consultation) -> dict:
    turns = db.query(ConsultationTranscript).filter(ConsultationTranscript.consultation_id == consultation.id).order_by(ConsultationTranscript.turn_index.asc()).all()
    out = []
    for t in turns:
        translations = db.query(Translation).filter(Translation.transcript_id == t.id).all()
        out.append({
            "turn_index": t.turn_index, "speaker": t.speaker, "original_language": t.original_language,
            "original_text": t.original_text, "timestamp": t.timestamp.isoformat(),
            "translations": [{"target_language": tr.target_language, "translated_text": tr.translated_text,
                              "provider": tr.provider, "confidence": tr.confidence, "uncertain": tr.uncertain} for tr in translations],
        })
    return {"consultation": {"id": consultation.id, "date": consultation.consultation_date.isoformat() if consultation.consultation_date else None,
                             "doctor": consultation.doctor_name, "status": consultation.status},
            "translation_provider": provider_name(), "human_interpreter_fallback": HUMAN_INTERPRETER_FALLBACK, "turns": out}


# ---------------- Consultation Memory Mode ----------------

def extract_summary_structure(turns: list[ConsultationTranscript], *, consultation_date: date | None) -> dict:
    """Deterministic extraction of a structured consultation draft (local fallback).

    Distinguishes patient statements from doctor statements. Never invents.
    Requires human review/confirmation before permanent storage.
    """
    patient_symptoms, doctor_statements, meds, tests, followup = [], [], [], [], []
    history = []

    for t in turns:
        txt = t.original_text.strip()
        low = txt.lower()
        speaker = t.speaker
        if speaker == "patient":
            # symptoms
            if any(w in low for w in ["pain", "fever", "cough", "headache", "nausea", "dizzy", "fatigue", "swelling", "rash", "vomit", "ache", "weak"]):
                patient_symptoms.append(txt)
            if any(w in low for w in ["since", "for ", "days", "weeks", "months", "yesterday", "last"]):
                history.append(txt)
        elif speaker == "doctor":
            doctor_statements.append(txt)
            if any(w in low for w in ["take", "prescribe", "tablet", "medicine", "dosage", "mg", "daily", "twice"]):
                meds.append(txt)
            if any(w in low for w in ["test", "scan", "x-ray", "blood", "lab", "mri", "ultrasound", "report"]):
                tests.append(txt)
            if any(w in low for w in ["follow up", "follow-up", "come back", "review", "return", "appointment", "after"]):
                followup.append(txt)

    return {
        "patient_described_symptoms": patient_symptoms,
        "symptom_duration": [t for t in history if any(w in t.lower() for w in ["since", "days", "weeks", "months"])],
        "relevant_medical_history": history,
        "doctor_statements": doctor_statements,
        "medication_discussion": meds,
        "tests_requested": tests,
        "follow_up_instructions": followup,
        "consultation_date": consultation_date.isoformat() if consultation_date else None,
        "patient_vs_doctor_note": "Patient statements are NOT the same as doctor statements; nothing is verified until clinician confirms.",
        "review_required": True,
    }


def create_summary_draft(db: Session, consultation: Consultation) -> ConsultationSummary:
    turns = db.query(ConsultationTranscript).filter(ConsultationTranscript.consultation_id == consultation.id).order_by(ConsultationTranscript.turn_index.asc()).all()
    structured = extract_summary_structure(turns, consultation_date=consultation.consultation_date)
    summary = ConsultationSummary(
        consultation_id=consultation.id, patient_id=consultation.patient_id,
        title=f"Consultation summary {consultation.consultation_date}", structured=structured,
        status="draft", generated_by="local_fallback",
    )
    db.add(summary)
    db.flush()
    return summary


def confirm_summary(db: Session, summary: ConsultationSummary, *, reviewer: User, structured_override: dict | None, note: str) -> ConsultationSummary:
    """Require review/confirmation; only then store as permanent medical memory."""
    if structured_override:
        summary.structured = structured_override
    summary.status = "confirmed"
    summary.reviewed_by = reviewer.id
    summary.confirmed_at = datetime.now(timezone.utc)
    db.flush()

    provenance = create_provenance(
        db, summary.patient_id, source_type="consultation_summary", source_name=summary.title,
        verification_status="confirmed", label="provider_verified" if reviewer.role == "doctor" else "patient_reported",
        confidence=1.0, supplied_by=reviewer, verified_by=reviewer,
    )
    add_event(
        db, summary.patient_id, event_type="consultation", title=summary.title,
        description=note or "Confirmed consultation summary.", event_date=consultation_date(summary),
        verification_status="confirmed", source_type="consultation_summary",
        created_by=reviewer.id, provenance=provenance,
    )
    record_audit(db, "consultation_summary_confirmed", actor=reviewer, resource_type="consultation_summary",
                 resource_id=summary.id, patient_id=summary.patient_id)
    return summary


def consultation_date(summary: ConsultationSummary) -> date | None:
    s = (summary.structured or {}).get("consultation_date")
    try:
        return date.fromisoformat(s) if s else None
    except (ValueError, TypeError):
        return None
