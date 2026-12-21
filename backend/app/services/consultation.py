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
# Patient-friendly plain-language summary labels (simple everyday words).
# Unlisted languages fall back to English labels; the conversation content
# itself is still shown in the patient's language (from the stored translations).
SUMMARY_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Consultation summary", "doctor": "Doctor", "date": "Date",
        "you_said": "What you told the doctor", "doctor_said": "What the doctor said",
        "medicines": "Medicines discussed", "tests": "Tests or scans discussed",
        "follow_up": "Follow-up",
        "nothing": "Not recorded in this conversation.",
        "no_turns": "No conversation has been recorded yet.",
        "draft_note": "This is a draft written in simple words from your conversation. It is not a diagnosis or medical advice. Please check that it is correct before saving.",
    },
    "te": {
        "title": "సంప్రదింపు సారాంశం", "doctor": "డాక్టర్", "date": "తేదీ",
        "you_said": "మీరు డాక్టర్‌కు చెప్పింది", "doctor_said": "డాక్టర్ చెప్పింది",
        "medicines": "చర్చించిన మందులు", "tests": "చర్చించిన పరీక్షలు / స్కాన్‌లు",
        "follow_up": "తదుపరి సంప్రదింపు (ఫాలో-అప్)",
        "nothing": "ఈ సంభాషణలో ఇది నమోదు కాలేదు.",
        "no_turns": "ఇంకా ఏ సంభాషణా నమోదు కాలేదు.",
        "draft_note": "ఇది మీ సంభాషణ ఆధారంగా సులభమైన మాటల్లో రూపొందించిన డ్రాఫ్ట్. ఇది వ్యాధి నిర్ధారణ లేదా వైద్య సలహా కాదు. సేవ్ చేసే ముందు ఇది సరైనదేనా చూడండి.",
    },
    "hi": {
        "title": "परामर्श का सारांश", "doctor": "डॉक्टर", "date": "तारीख़",
        "you_said": "आपने डॉक्टर को क्या बताया", "doctor_said": "डॉक्टर ने क्या कहा",
        "medicines": "जिन दवाओं पर बात हुई", "tests": "जिन जाँचों या स्कैन पर बात हुई",
        "follow_up": "अगली मुलाकात (फ़ॉलो-अप)",
        "nothing": "इस बातचीत में यह दर्ज नहीं हुआ।",
        "no_turns": "अभी तक कोई बातचीत दर्ज नहीं हुई है।",
        "draft_note": "यह आपकी बातचीत से आसान शब्दों में बनाया गया मसौदा है। यह बीमारी का निदान या डॉक्टरी सलाह नहीं है। सहेजने से पहले जाँच लें कि यह सही है।",
    },
    "ur": {
        "title": "مشورے کا خلاصہ", "doctor": "ڈاکٹر", "date": "تاریخ",
        "you_said": "آپ نے ڈاکٹر کو کیا بتایا", "doctor_said": "ڈاکٹر نے کیا کہا",
        "medicines": "جن دواؤں پر بات ہوئی", "tests": "جن جانچ یا اسکین پر بات ہوئی",
        "follow_up": "اگلی ملاقات (فالو اپ)",
        "nothing": "اس گفتگو میں یہ درج نہیں ہوا۔",
        "no_turns": "ابھی تک کوئی گفتگو درج نہیں ہوئی۔",
        "draft_note": "یہ آپ کی گفتگو سے آسان الفاظ میں تیار کردہ مسودہ ہے۔ یہ بیماری کی تشخیص یا طبی مشورہ نہیں ہے۔ محفوظ کرنے سے پہلے جانچ لیں کہ یہ درست ہے۔",
    },
    "ta": {
        "title": "ஆலோசனைச் சுருக்கம்", "doctor": "மருத்துவர்", "date": "தேதி",
        "you_said": "நீங்கள் மருத்துவரிடம் சொன்னது", "doctor_said": "மருத்துவர் சொன்னது",
        "medicines": "பேசப்பட்ட மருந்துகள்", "tests": "பேசப்பட்ட பரிசோதனைகள் / ஸ்கேன்கள்",
        "follow_up": "அடுத்த சந்திப்பு (ஃபாலோ-அப்)",
        "nothing": "இந்த உரையாடலில் இது பதிவாகவில்லை.",
        "no_turns": "இதுவரை எந்த உரையாடலும் பதிவாகவில்லை.",
        "draft_note": "இது உங்கள் உரையாடலிலிருந்து எளிய வார்த்தைகளில் தயாரிக்கப்பட்ட வரைவு. இது நோய் கண்டறிதல் அல்லது மருத்துவ ஆலோசனை அல்ல. சேமிக்கும் முன் இது சரியா என்று பாருங்கள்.",
    },
    "kn": {
        "title": "ಸಮಾಲೋಚನೆಯ ಸಾರಾಂಶ", "doctor": "ವೈದ್ಯರು", "date": "ದಿನಾಂಕ",
        "you_said": "ನೀವು ವೈದ್ಯರಿಗೆ ಹೇಳಿದ್ದು", "doctor_said": "ವೈದ್ಯರು ಹೇಳಿದ್ದು",
        "medicines": "ಚರ್ಚಿಸಿದ ಔಷಧಗಳು", "tests": "ಚರ್ಚಿಸಿದ ಪರೀಕ್ಷೆಗಳು / ಸ್ಕ್ಯಾನ್‌ಗಳು",
        "follow_up": "ಮುಂದಿನ ಭೇಟಿ (ಫಾಲೋ-ಅಪ್)",
        "nothing": "ಈ ಸಂಭಾಷಣೆಯಲ್ಲಿ ಇದು ದಾಖಲಾಗಿಲ್ಲ.",
        "no_turns": "ಇನ್ನೂ ಯಾವುದೇ ಸಂಭಾಷಣೆ ದಾಖಲಾಗಿಲ್ಲ.",
        "draft_note": "ಇದು ನಿಮ್ಮ ಸಂಭಾಷಣೆಯಿಂದ ಸರಳ ಪದಗಳಲ್ಲಿ ಸಿದ್ಧಪಡಿಸಿದ ಕರಡು. ಇದು ರೋಗ ನಿರ್ಣಯ ಅಥವಾ ವೈದ್ಯಕೀಯ ಸಲಹೆಯಲ್ಲ. ಉಳಿಸುವ ಮೊದಲು ಇದು ಸರಿಯೇ ಎಂದು ಪರಿಶೀಲಿಸಿ.",
    },
    "ml": {
        "title": "കൂടിക്കാഴ്ചയുടെ സാരാംശം", "doctor": "ഡോക്ടർ", "date": "തീയതി",
        "you_said": "നിങ്ങൾ ഡോക്ടറിനോട് പറഞ്ഞത്", "doctor_said": "ഡോക്ടർ പറഞ്ഞത്",
        "medicines": "സംസാരിച്ച മരുന്നുകൾ", "tests": "സംസാരിച്ച പരിശോധനകൾ / സ്കാനുകൾ",
        "follow_up": "അടുത്ത കൂടിക്കാഴ്ച (ഫോളോ-അപ്പ്)",
        "nothing": "ഈ സംഭാഷണത്തിൽ ഇത് രേഖപ്പെടുത്തിയിട്ടില്ല.",
        "no_turns": "ഇതുവരെ ഒരു സംഭാഷണവും രേഖപ്പെടുത്തിയിട്ടില്ല.",
        "draft_note": "ഇത് നിങ്ങളുടെ സംഭാഷണത്തിൽ നിന്ന് ലളിതമായ വാക്കുകളിൽ തയ്യാറാക്കിയ കരടാണ്. ഇത് രോഗനിർണയമോ വൈദ്യോപദേശമോ അല്ല. സേവ് ചെയ്യുന്നതിന് മുമ്പ് ഇത് ശരിയാണോ എന്ന് പരിശോധിക്കുക.",
    },
    "bn": {
        "title": "পরামর্শের সারসংক্ষেপ", "doctor": "ডাক্তার", "date": "তারিখ",
        "you_said": "আপনি ডাক্তারকে যা বলেছেন", "doctor_said": "ডাক্তার যা বলেছেন",
        "medicines": "যেসব ওষুধ নিয়ে আলোচনা হয়েছে", "tests": "যেসব পরীক্ষা বা স্ক্যান নিয়ে আলোচনা হয়েছে",
        "follow_up": "পরবর্তী সাক্ষাৎ (ফলো-আপ)",
        "nothing": "এই কথোপকথনে এটি নথিভুক্ত হয়নি।",
        "no_turns": "এখনও কোনো কথোপকথন নথিভুক্ত হয়নি।",
        "draft_note": "এটি আপনার কথোপকথন থেকে সহজ ভাষায় তৈরি একটি খসড়া। এটি রোগ নির্ণয় বা চিকিৎসা পরামর্শ নয়। সংরক্ষণের আগে যাচাই করুন এটি সঠিক কি না।",
    },
}

_SYMPTOM_WORDS = ["pain", "fever", "cough", "headache", "nausea", "dizzy", "fatigue", "swelling", "rash", "vomit", "ache", "weak"]
_HISTORY_WORDS = ["since", "for ", "days", "weeks", "months", "yesterday", "last"]
_MED_WORDS = ["take", "prescribe", "tablet", "medicine", "dosage", "mg", "daily", "twice"]
_TEST_WORDS = ["test", "scan", "x-ray", "blood", "lab", "mri", "ultrasound", "report"]
_FOLLOWUP_WORDS = ["follow up", "follow-up", "come back", "review", "return", "appointment", "after"]
_BUCKET_KEYS = ("patient_all", "doctor_all", "symptoms", "history", "meds", "tests", "followup")


def _labels(language: str) -> dict[str, str]:
    return SUMMARY_LABELS.get((language or "en").lower(), SUMMARY_LABELS["en"])


def _collect_summary(turns: list[ConsultationTranscript], texts: dict | None = None) -> tuple[dict, dict]:
    """Classify turns using their ENGLISH text, but keep both versions of each line.

    Returns (english_buckets, localized_buckets). Classification is keyword-based on
    the English text so Telugu/Hindi speech (translated to English) is understood.
    """
    en = {k: [] for k in _BUCKET_KEYS}
    loc = {k: [] for k in _BUCKET_KEYS}
    for t in turns:
        pair = (texts or {}).get(getattr(t, "id", None), {})
        e = (pair.get("en") or t.original_text or "").strip()
        l = (pair.get("local") or e).strip()
        if not e:
            continue
        low = e.lower()
        if t.speaker == "patient":
            en["patient_all"].append(e); loc["patient_all"].append(l)
            if any(w in low for w in _SYMPTOM_WORDS):
                en["symptoms"].append(e); loc["symptoms"].append(l)
            if any(w in low for w in _HISTORY_WORDS):
                en["history"].append(e); loc["history"].append(l)
        elif t.speaker == "doctor":
            en["doctor_all"].append(e); loc["doctor_all"].append(l)
            if any(w in low for w in _MED_WORDS):
                en["meds"].append(e); loc["meds"].append(l)
            if any(w in low for w in _TEST_WORDS):
                en["tests"].append(e); loc["tests"].append(l)
            if any(w in low for w in _FOLLOWUP_WORDS):
                en["followup"].append(e); loc["followup"].append(l)
    return en, loc


def _structure_from(en: dict, cdate: date | None) -> dict:
    return {
        "patient_described_symptoms": en["symptoms"],
        "symptom_duration": [t for t in en["history"] if any(w in t.lower() for w in ["since", "days", "weeks", "months"])],
        "relevant_medical_history": en["history"],
        "doctor_statements": en["doctor_all"],
        "medication_discussion": en["meds"],
        "tests_requested": en["tests"],
        "follow_up_instructions": en["followup"],
        "consultation_date": cdate.isoformat() if cdate else None,
        "patient_vs_doctor_note": "Patient statements are NOT the same as doctor statements; nothing is verified until clinician confirms.",
        "review_required": True,
    }


def extract_summary_structure(turns: list[ConsultationTranscript], *, consultation_date: date | None, texts: dict | None = None) -> dict:
    """Deterministic extraction of a structured consultation draft (local fallback).

    Distinguishes patient statements from doctor statements. Never invents.
    Requires human review/confirmation before permanent storage.
    """
    en, _ = _collect_summary(turns, texts)
    return _structure_from(en, consultation_date)


def _turn_text_maps(db: Session, turns: list[ConsultationTranscript], patient_lang: str) -> dict:
    """For each turn: English text (for classification) and patient-language text (for display)."""
    texts: dict = {}
    for t in turns:
        trs = db.query(Translation).filter(Translation.transcript_id == t.id).all()
        by_lang = {tr.target_language: tr for tr in trs if (tr.translated_text or "").strip()}
        original = (t.original_text or "").strip()
        orig_lang = (t.original_language or "").lower()

        def usable(tr: Translation | None) -> bool:
            # Simulation/placeholder passthrough is not a real translation.
            return bool(
                tr and tr.provider not in ("unavailable", "local_simulation", "")
                and tr.translated_text.strip() and tr.translated_text.strip() != original
            )

        if orig_lang == "en":
            en_text = original
        else:
            tr = by_lang.get("en")
            en_text = tr.translated_text.strip() if usable(tr) else original

        if patient_lang == "en":
            local_text = en_text
        elif orig_lang == patient_lang:
            local_text = original
        else:
            tr = by_lang.get(patient_lang)
            local_text = tr.translated_text.strip() if usable(tr) else en_text
        texts[t.id] = {"en": en_text, "local": local_text}
    return texts


def _fmt_date(d: date | None) -> str:
    return d.strftime("%d %b %Y") if d else ""


def build_plain_summary(buckets: dict, *, labels: dict[str, str], doctor_name: str = "",
                        cdate: date | None = None, has_turns: bool = True) -> str:
    """Human-readable draft summary. No JSON, no codes — sentences a patient can read."""
    lines = [labels["title"]]
    meta = []
    if doctor_name:
        meta.append(f"{labels['doctor']}: {doctor_name}")
    if cdate:
        meta.append(f"{labels['date']}: {_fmt_date(cdate)}")
    if meta:
        lines.append(" · ".join(meta))
    lines.append("")

    if not has_turns:
        lines.append(labels["no_turns"])
    else:
        def section(heading: str, items: list[str]) -> None:
            lines.append(f"{heading}:")
            if items:
                for it in items:
                    lines.append(f"  • {it}")
            else:
                lines.append(f"  • {labels['nothing']}")
            lines.append("")

        section(labels["you_said"], buckets["patient_all"])
        section(labels["doctor_said"], buckets["doctor_all"])
        section(labels["medicines"], buckets["meds"])
        section(labels["tests"], buckets["tests"])
        section(labels["follow_up"], buckets["followup"])

    lines.append(labels["draft_note"])
    return "\n".join(lines).strip()


def create_summary_draft(db: Session, consultation: Consultation) -> ConsultationSummary:
    turns = db.query(ConsultationTranscript).filter(ConsultationTranscript.consultation_id == consultation.id).order_by(ConsultationTranscript.turn_index.asc()).all()
    patient_lang = (consultation.language or "en").lower()
    texts = _turn_text_maps(db, turns, patient_lang)
    en_buckets, loc_buckets = _collect_summary(turns, texts)
    structured = _structure_from(en_buckets, consultation.consultation_date)
    plain_en = build_plain_summary(
        en_buckets, labels=SUMMARY_LABELS["en"], doctor_name=consultation.doctor_name,
        cdate=consultation.consultation_date, has_turns=bool(turns),
    )
    plain_local = plain_en if patient_lang == "en" else build_plain_summary(
        loc_buckets, labels=_labels(patient_lang), doctor_name=consultation.doctor_name,
        cdate=consultation.consultation_date, has_turns=bool(turns),
    )
    summary = ConsultationSummary(
        consultation_id=consultation.id, patient_id=consultation.patient_id,
        title=f"Consultation summary {consultation.consultation_date}", structured=structured,
        plain_summary=plain_local, plain_summary_english=plain_en, plain_summary_language=patient_lang,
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
    # Patients confirming their own summary: keep the readable text in their language.
    body = summary.plain_summary if (reviewer.role == "patient" and summary.plain_summary) else (summary.plain_summary_english or summary.plain_summary)
    note_clean = (note or "").strip()
    if note_clean and note_clean.lower() in ("reviewed", "reviewed by user", "reviewed and confirmed by user"):
        note_clean = ""  # generic placeholder adds nothing to the stored memory
    description = body or "Confirmed consultation summary."
    if note_clean:
        description = f"{description}\n\nPatient/clinician note: {note_clean}"
    add_event(
        db, summary.patient_id, event_type="consultation", title=summary.title,
        description=description, event_date=consultation_date(summary),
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
