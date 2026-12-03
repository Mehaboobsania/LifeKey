"""Multilingual consultation assistant endpoints + live WebSocket."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.db import SessionLocal, get_db
from app.core.rbac import Principal
from app.core.security import decode_access_token
from app.models import Consultation, ConsultationSummary, PatientProfile, User
from app.schemas import ConsultationCreate, SummaryConfirmRequest, TurnCreate, TranslationOut
from app.services.consultation import (
    HUMAN_INTERPRETER_FALLBACK,
    add_turn,
    confirm_summary,
    consultation_view,
    create_consultation,
    create_summary_draft,
)
from app.speech.languages import LANGUAGES, PRIORITY_CODES
from app.speech.speech_providers import speech_provider_name, tts_available, tts_provider_name
from app.speech.translation import provider_name, translate

router = APIRouter(prefix="/consultations", tags=["consultations"])


@router.get("/languages")
def languages():
    return {"languages": LANGUAGES, "priority": PRIORITY_CODES}


@router.get("/provider-status")
def provider_status():
    return {
        "speech_provider": speech_provider_name(),
        "translation_provider": provider_name(),
        "tts_provider": tts_provider_name(),
        "tts_server_available": tts_available(),
        "browser_tts_supported_hint": "Browser speechSynthesis used client-side when available.",
        "simulation_mode": provider_name() == "local_simulation",
        "honest_status": (
            "local_simulation mode: NO live speech-to-text or real translation is configured. "
            "Text simulation works; voice capture requires a configured provider + human review."
        ),
        "human_interpreter_fallback": HUMAN_INTERPRETER_FALLBACK,
        "audio_retention_default": False,
        "requires_explicit_consent": True,
    }


@router.post("/translate", response_model=TranslationOut)
def translate_text(text: str, source_language: str, target_language: str, principal: Principal = Depends(get_current_user)):
    r = translate(text, source_language, target_language)
    return TranslationOut(original_text=r.original_text, translated_text=r.translated_text, source_language=r.source_language,
                          target_language=r.target_language, provider=r.provider, confidence=r.confidence, uncertain=r.uncertain)


@router.post("", status_code=201)
def start_consultation(payload: ConsultationCreate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = patient_for_user(db, principal.user) if principal.role == "patient" else None
    # doctor creating for a patient requires access; here patient self-start default
    if patient is None:
        raise HTTPException(status_code=400, detail="Only a patient can start their own consultation session in this build; doctor-added records use /events or /prescriptions.")
    try:
        c = create_consultation(
            db, patient.id, doctor_id=principal.user.id if principal.role == "doctor" else None,
            doctor_name=payload.doctor_name, hospital=payload.hospital, reason=payload.reason, language=payload.language,
            patient_language=payload.patient_language, doctor_language=payload.doctor_language,
            patient_consent=payload.patient_consent, doctor_consent=payload.doctor_consent, created_by=principal.user,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    # remember chosen languages
    c.language = payload.patient_language
    db.commit(); db.refresh(c)
    return {"id": c.id, "status": c.status, "patient_language": payload.patient_language, "doctor_language": payload.doctor_language}


@router.post("/{consultation_id}/turns")
def add_consultation_turn(consultation_id: str, payload: TurnCreate, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Consultation, consultation_id)
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    _authorize_consultation(db, principal, c)
    # infer target language: patient speaks patient_language -> doctor gets English-ish; we use explicit or counterpart
    target = payload.target_language or ("en" if payload.speaker == "patient" else c.language or "en")
    try:
        transcript, translation = add_turn(
            db, c, speaker=payload.speaker, original_language=payload.original_language, original_text=payload.original_text,
            target_language=target, consent_confirmed=payload.consent_confirmed,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()
    return {
        "turn_index": transcript.turn_index, "speaker": transcript.speaker, "original_language": transcript.original_language,
        "original_text": transcript.original_text, "translated_text": translation.translated_text,
        "target_language": translation.target_language, "provider": translation.provider,
        "confidence": translation.confidence, "uncertain": translation.uncertain, "timestamp": transcript.timestamp.isoformat(),
    }


@router.get("/{consultation_id}")
def get_consultation(consultation_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Consultation, consultation_id)
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    _authorize_consultation(db, principal, c)
    return consultation_view(db, c)


@router.post("/{consultation_id}/summary")
def draft_summary(consultation_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Consultation, consultation_id)
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    _authorize_consultation(db, principal, c)
    s = create_summary_draft(db, c)
    db.commit(); db.refresh(s)
    return {"id": s.id, "status": s.status, "structured": s.structured, "review_required": True}


@router.post("/summaries/{summary_id}/confirm")
def confirm_consultation_summary(summary_id: str, payload: SummaryConfirmRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.get(ConsultationSummary, summary_id)
    if not s:
        raise HTTPException(status_code=404, detail="Summary not found.")
    _authorize_patient(db, principal, s.patient_id)
    confirm_summary(db, s, reviewer=principal.user, structured_override=payload.structured, note=payload.note)
    db.commit(); db.refresh(s)
    return {"id": s.id, "status": s.status, "confirmed_at": s.confirmed_at.isoformat() if s.confirmed_at else None}


@router.post("/{consultation_id}/end")
def end_consultation(consultation_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Consultation, consultation_id)
    if not c:
        raise HTTPException(status_code=404, detail="Consultation not found.")
    _authorize_consultation(db, principal, c)
    c.status = "ended"
    db.commit()
    return {"status": "ended"}


def _authorize_consultation(db: Session, principal: Principal, c: Consultation) -> None:
    _authorize_patient(db, principal, c.patient_id)


def _authorize_patient(db: Session, principal: Principal, patient_id: str) -> None:
    p = db.get(PatientProfile, patient_id)
    if p and p.user_id == principal.id:
        return
    from app.core.rbac import require_patient_access

    require_patient_access(db, principal, patient_id, scope="consultations")


# ---------------- Live WebSocket ----------------
class ConsultationHub:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = {}

    async def connect(self, room: str, ws: WebSocket):
        await ws.accept()
        self.rooms.setdefault(room, set()).add(ws)

    def disconnect(self, room: str, ws: WebSocket):
        self.rooms.get(room, set()).discard(ws)

    async def broadcast(self, room: str, message: dict):
        for ws in list(self.rooms.get(room, set())):
            try:
                await ws.send_json(message)
            except Exception:
                self.rooms.get(room, set()).discard(ws)


hub = ConsultationHub()


@router.websocket("/ws/{consultation_id}")
async def consultation_ws(websocket: WebSocket, consultation_id: str, token: str | None = None):
    # authenticate websocket
    payload = decode_access_token(token) if token else None
    if not payload:
        await websocket.close(code=4401)
        return
    db = SessionLocal()
    try:
        user = db.get(User, payload.get("sub"))
        consultation = db.get(Consultation, consultation_id)
        if not user or not consultation:
            await websocket.close(code=4404); return
        # authorisation
        try:
            _authorize_patient(db, Principal(user), consultation.patient_id)
        except Exception:
            await websocket.close(code=4403); return

        await hub.connect(consultation_id, websocket)
        await websocket.send_json({"type": "connected", "consultation_id": consultation_id})
        try:
            while True:
                data = await websocket.receive_json()
                # live turn over websocket
                if data.get("type") == "turn":
                    target = data.get("target_language") or "en"
                    result = translate(data.get("original_text", ""), data.get("original_language", "en"), target)
                    try:
                        transcript, translation = add_turn(
                            db, consultation, speaker=data.get("speaker", "unknown"),
                            original_language=data.get("original_language", "en"), original_text=data.get("original_text", ""),
                            target_language=target, consent_confirmed=bool(data.get("consent_confirmed")),
                        )
                        db.commit()
                        msg = {"type": "turn", "turn_index": transcript.turn_index, "speaker": transcript.speaker,
                               "original_language": transcript.original_language, "original_text": transcript.original_text,
                               "translated_text": translation.translated_text, "target_language": target,
                               "provider": translation.provider, "confidence": translation.confidence, "uncertain": translation.uncertain,
                               "timestamp": transcript.timestamp.isoformat()}
                    except ValueError as e:
                        msg = {"type": "error", "message": str(e)}
                    await hub.broadcast(consultation_id, msg)
                elif data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass
    finally:
        hub.disconnect(consultation_id, websocket)
        db.close()
