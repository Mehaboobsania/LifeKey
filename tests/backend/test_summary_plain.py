"""Plain-language, patient-language consultation summaries (never raw JSON for patients)."""
from __future__ import annotations

from conftest import API, auth, login, register

from app.speech.translation import TranslationResult


def _patient(client, email="summarypat@example.com"):
    register(client, email=email, role="patient", full_name="Summary Pat", first_name="Summary", last_name="Pat")
    tok = login(client, email, "Password123!")
    return tok


def test_plain_summary_english_is_readable_and_requires_confirmation(client, db):
    tok = _patient(client)
    c = client.post(f"{API}/consultations", headers=auth(tok), json={
        "doctor_name": "Dr Rao", "patient_language": "en", "doctor_language": "en",
        "patient_consent": True, "doctor_consent": True}).json()
    cid = c["id"]
    client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={
        "speaker": "patient", "original_language": "en",
        "original_text": "I have had a headache for 3 days.", "consent_confirmed": True})
    client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={
        "speaker": "doctor", "original_language": "en",
        "original_text": "Take tablet paracetamol 500 mg twice daily. Follow up in 2 weeks.",
        "consent_confirmed": True})

    s = client.post(f"{API}/consultations/{cid}/summary", headers=auth(tok)).json()
    assert s["status"] == "draft" and s["review_required"] is True
    assert s["plain_summary_language"] == "en"
    plain = s["plain_summary"]
    assert plain == s["plain_summary_english"]
    assert "Consultation summary" in plain
    assert "Dr Rao" in plain
    assert "What you told the doctor:" in plain
    assert "I have had a headache for 3 days." in plain
    assert "What the doctor said:" in plain
    assert "Take tablet paracetamol 500 mg twice daily." in plain
    assert "Medicines discussed:" in plain
    assert "Follow-up:" in plain
    assert "not a diagnosis or medical advice" in plain.lower()
    # The patient-facing text is prose, not JSON.
    assert "{" not in plain and '"patient_described_symptoms"' not in plain

    # Confirmation stores the readable summary (plus the patient's note) in memory.
    conf = client.post(f"{API}/consultations/summaries/{s['id']}/confirm", headers=auth(tok),
                       json={"note": "The headache started 3 days ago"}).json()
    assert conf["status"] == "confirmed"
    from app.models import ConsultationSummary, MedicalEvent

    row = db.get(ConsultationSummary, s["id"])
    assert row.status == "confirmed" and row.plain_summary
    ev = db.query(MedicalEvent).filter(MedicalEvent.source_type == "consultation_summary",
                                       MedicalEvent.description.like("%The headache started 3 days ago%")).first()
    assert ev is not None
    assert "Consultation summary" in ev.description
    assert "What you told the doctor" in ev.description


def test_plain_summary_uses_patient_language_and_real_translations(client, monkeypatch):
    import app.services.consultation as cs

    patient_te = "నాకు తలనొప్పి ఉంది"
    doctor_en = "Take tablet paracetamol 500 mg twice daily. Follow up in 2 weeks."
    doctor_te = "రోజుకు రెండుసార్లు ప్యారాసిటమాల్ 500 మి.గ్రా. టాబ్లెట్ తీసుకోండి. 2 వారాల తర్వాత తిరిగి రండి."

    def fake_translate(text, src, tgt):
        if (src, tgt) == ("te", "en"):
            return TranslationResult(text, "I have a headache", src, tgt, "nllb_local", 0.75, False)
        if (src, tgt) == ("en", "te"):
            return TranslationResult(text, doctor_te, src, tgt, "nllb_local", 0.75, False)
        return TranslationResult(text, text, src, tgt, "nllb_local", 1.0, False)

    monkeypatch.setattr(cs, "translate", fake_translate)

    tok = _patient(client, "summarytel@example.com")
    c = client.post(f"{API}/consultations", headers=auth(tok), json={
        "doctor_name": "Dr Rao", "patient_language": "te", "doctor_language": "en",
        "patient_consent": True, "doctor_consent": True}).json()
    cid = c["id"]
    client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={
        "speaker": "patient", "original_language": "te", "original_text": patient_te, "consent_confirmed": True})
    client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={
        "speaker": "doctor", "original_language": "en", "original_text": doctor_en, "consent_confirmed": True})

    s = client.post(f"{API}/consultations/{cid}/summary", headers=auth(tok)).json()
    plain = s["plain_summary"]
    assert s["plain_summary_language"] == "te"
    # Telugu headings and Telugu content (patient's own words + translated doctor advice).
    assert "సంప్రదింపు సారాంశం" in plain
    assert "మీరు డాక్టర్‌కు చెప్పింది:" in plain
    assert "డాక్టర్ చెప్పింది:" in plain
    assert patient_te in plain
    assert doctor_te in plain
    assert "డాక్టర్: Dr Rao" in plain
    # English version is available separately for clinicians / sharing.
    assert "What you told the doctor:" in s["plain_summary_english"]
    assert "Take tablet paracetamol 500 mg twice daily." in s["plain_summary_english"]
    assert doctor_te not in s["plain_summary_english"]
    # Structured English data still exists for the integrity pipeline (hidden in UI).
    assert s["structured"]["patient_described_symptoms"] == ["I have a headache"]
    assert any("paracetamol" in x.lower() for x in s["structured"]["medication_discussion"])


def test_summary_of_empty_consultation_is_honest(client):
    tok = _patient(client, "summaryempty@example.com")
    c = client.post(f"{API}/consultations", headers=auth(tok), json={
        "doctor_name": "Dr Rao", "patient_language": "hi", "doctor_language": "en",
        "patient_consent": True, "doctor_consent": True}).json()
    s = client.post(f"{API}/consultations/{c['id']}/summary", headers=auth(tok)).json()
    assert s["plain_summary_language"] == "hi"
    assert "परामर्श का सारांश" in s["plain_summary"]
    assert "अभी तक कोई बातचीत दर्ज नहीं हुई है।" in s["plain_summary"]
    assert s["structured"]["doctor_statements"] == []
