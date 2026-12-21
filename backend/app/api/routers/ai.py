"""AI medical-history assistant (RAG) + consultation context brief."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.ai.provider import generate_answer, provider_name
from app.ai.rag import NOT_MEDICAL_ADVICE, build_context, retrieve
from app.api.deps import get_current_user
from app.api.routers.patients import patient_for_user
from app.core.audit import record_audit
from app.core.db import get_db
from app.core.rbac import Principal, require_patient_access
from app.models import AIConversation, AIMessage, ContextBrief, PatientProfile
from app.schemas import BriefShareRequest, ChatRequest, ChatResponse, Citation
from app.services.brief import generate_brief

router = APIRouter(tags=["ai"])


def _resolve_patient(db: Session, principal: Principal, patient_id: str | None, scope: str = "chat") -> PatientProfile:
    if patient_id:
        require_patient_access(db, principal, patient_id, scope=scope)
        return db.get(PatientProfile, patient_id)
    return patient_for_user(db, principal.user)


@router.get("/ai/status")
def ai_status():
    return {"ai_provider": provider_name(), "not_medical_advice": NOT_MEDICAL_ADVICE,
            "grounded_retrieval": True, "local_fallback": provider_name() == "local_fallback" or provider_name() == "local"}


@router.post("/ai/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = _resolve_patient(db, principal, patient_id)

    # Retrieval + answer generation happen BEFORE any database write so a slow
    # external LLM call never holds the SQLite write lock.
    chunks = retrieve(db, patient.id, payload.question)
    context = build_context(chunks)
    result = generate_answer(payload.question, context)

    conversation = None
    if payload.conversation_id:
        conversation = db.get(AIConversation, payload.conversation_id)
    if conversation is None:
        conversation = AIConversation(patient_id=patient.id, user_id=principal.user.id, title=payload.question[:80])
        db.add(conversation); db.flush()

    db.add(AIMessage(conversation_id=conversation.id, role="user", content=payload.question))

    citations = [
        Citation(document_id=c.document_id, document_title=c.document_title, page=c.page,
                 source_date=_safe_date(c.source_date), verification_status=c.verification_status, evidence=c.text[:300])
        for c in chunks
    ]
    db.add(AIMessage(conversation_id=conversation.id, role="assistant", content=result.text, citations=[c.model_dump(mode="json") for c in citations]))
    record_audit(db, "ai_chat_query", actor=principal.user, resource_type="ai_conversation", resource_id=conversation.id, patient_id=patient.id)
    db.commit()

    abstained = len(chunks) == 0
    evidence_trail = [
        {"n": i + 1, "used_for": "grounding", "source_type": c.source_type, "document_id": c.document_id,
         "document_title": c.document_title, "page": c.page, "source_date": c.source_date,
         "verification_status": c.verification_status, "score": round(c.score, 3), "excerpt": c.text[:200]}
        for i, c in enumerate(chunks)
    ]
    return ChatResponse(
        answer=result.text, citations=citations, grounded=result.grounded,
        not_medical_advice=NOT_MEDICAL_ADVICE, conversation_id=conversation.id,
        ai_provider=result.provider, information_available=len(chunks) > 0,
        evidence_trail=evidence_trail, abstained=abstained,
    )


def _safe_date(s):
    from datetime import date

    try:
        return date.fromisoformat(s) if s else None
    except (ValueError, TypeError):
        return None


@router.get("/ai/conversations")
def conversations(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = patient_for_user(db, principal.user)
    convs = db.query(AIConversation).filter(AIConversation.patient_id == patient.id, AIConversation.user_id == principal.user.id).order_by(AIConversation.created_at.desc()).all()
    return [{"id": c.id, "title": c.title, "created_at": c.created_at.isoformat()} for c in convs]


# ---------------- Consultation context brief ----------------
@router.post("/briefs", status_code=201)
def create_brief(patient_id: str | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = _resolve_patient(db, principal, patient_id, scope="timeline")
    content = generate_brief(db, patient)
    brief = ContextBrief(patient_id=patient.id, created_by=principal.user.id, content=content, status="draft")
    db.add(brief); db.commit(); db.refresh(brief)
    return {"id": brief.id, "content": brief.content, "share_selection": brief.share_selection, "status": brief.status}


@router.get("/briefs")
def list_briefs(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = patient_for_user(db, principal.user)
    return db.query(ContextBrief).filter(ContextBrief.patient_id == patient.id).order_by(ContextBrief.created_at.desc()).all()


@router.put("/briefs/{brief_id}/share-selection")
def set_share_selection(brief_id: str, payload: BriefShareRequest, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    b = db.get(ContextBrief, brief_id)
    if not b:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Brief not found.")
    patient = patient_for_user(db, principal.user)
    require_patient_access(db, principal, patient.id)
    b.share_selection = payload.share_selection
    db.commit()
    return {"id": b.id, "share_selection": b.share_selection}


@router.get("/briefs/{brief_id}/pdf")
def brief_pdf(brief_id: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Downloadable PDF consultation brief."""
    from app.services.export import _wrap
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    import io

    b = db.get(ContextBrief, brief_id)
    if not b:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Brief not found.")
    require_patient_access(db, principal, b.patient_id)
    patient = db.get(PatientProfile, b.patient_id)

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 20 * mm
    c.setFont("Helvetica-Bold", 15); c.drawString(20 * mm, y, "LIFEKEY — Consultation Context Brief"); y -= 10
    c.setFont("Helvetica", 9); c.drawString(20 * mm, y, f"Patient: {patient.patient_code}   Generated draft. NOT a diagnosis. Review & select what to share."); y -= 8
    content = b.content
    sections = [
        ("Relevant medical history", content.get("relevant_medical_history")),
        ("Documented allergies", content.get("documented_allergies")),
        ("Current & recent medications", content.get("current_and_recent_medications")),
        ("Recent laboratory investigations", content.get("recent_laboratory_investigations")),
        ("Unresolved conflicts", content.get("unresolved_conflicts")),
        ("Missing / uncertain information", content.get("missing_or_uncertain_information")),
        ("Patient questions", content.get("patient_questions")),
    ]
    for title, items in sections:
        if y < 25 * mm:
            c.showPage(); y = height - 20 * mm
        c.setFont("Helvetica-Bold", 11); c.drawString(20 * mm, y, title); y -= 6
        c.setFont("Helvetica", 9)
        if not items:
            c.drawString(22 * mm, y, "- Not documented"); y -= 5
        else:
            for it in items[:20]:
                text = _format_item(it)
                for chunk in _wrap(text, 100):
                    if y < 20 * mm:
                        c.showPage(); y = height - 20 * mm; c.setFont("Helvetica", 9)
                    c.drawString(22 * mm, y, chunk); y -= 4.5
                y -= 1
        y -= 3
    c.showPage(); c.save()
    return Response(content=buf.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="lifekey-brief-{brief_id}.pdf"'})


def _format_item(it) -> str:
    if isinstance(it, str):
        return "- " + it
    if isinstance(it, dict):
        parts = [f"{k}: {v}" for k, v in it.items() if v not in (None, "", [], {})]
        return "- " + "; ".join(parts)
    return "- " + str(it)


@router.post("/ai/messages/{message_id}/correct")
def correct_ai_message(message_id: str, corrected: str, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """User corrects an AI answer; correction recorded (audited); does not alter source records."""
    from app.core.audit import record_audit
    from app.models import AIMessage

    msg = db.get(AIMessage, message_id)
    if not msg:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Message not found.")
    conv = db.get(AIConversation, msg.conversation_id)
    if not conv or conv.user_id != principal.user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="Not your conversation.")
    record_audit(db, "ai_answer_corrected", actor=principal.user, resource_type="ai_message", resource_id=message_id,
                 patient_id=conv.patient_id, metadata={"corrected": corrected[:1000]})
    db.commit()
    return {"status": "correction_recorded", "note": "Correction logged for review; source medical records unchanged; nothing fabricated."}
