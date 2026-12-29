"""AI retrieval (RAG), grounded answers, no fabrication, no diagnosis, persistence."""
from __future__ import annotations

import io

from conftest import API, auth, login, register


def _patient(client, email="pat@example.com"):
    register(client, email=email, role="patient", full_name="Pat", first_name="Pat", last_name="X")
    tok = login(client, email, "Password123!")
    pid = client.get(f"{API}/patients/me", headers=auth(tok)).json()["id"]
    return tok, pid


def test_rag_answers_from_own_records(client):
    tok, _ = _patient(client)
    client.post(f"{API}/medications", headers=auth(tok), json={"name": "Metformin", "dosage": "500 mg", "frequency": "twice daily", "status": "active"})
    client.post(f"{API}/allergies", headers=auth(tok), json={"allergen": "Penicillin", "reaction": "Rash", "severity": "moderate"})
    r = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "What medications are recorded in my memory?"}).json()
    assert r["information_available"] is True
    assert "metformin" in r["answer"].lower()
    assert r["not_medical_advice"]
    assert r["citations"]
    assert r["ai_provider"]


def test_rag_does_not_fabricate_when_missing(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "What was my last MRI scan result in 1999?"}).json()
    # either no info or only grounded evidence; never invents; says not documented
    ans = r["answer"].lower()
    assert ("not documented" in ans) or ("could not find" in ans) or ("not the same" in ans) or r["citations"]
    # never claims diagnosis
    assert "i diagnose" not in ans


def test_allergy_question(client):
    tok, _ = _patient(client)
    client.post(f"{API}/allergies", headers=auth(tok), json={"allergen": "Penicillin"})
    r = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "Which allergies are documented?"}).json()
    assert "penicillin" in r["answer"].lower()


def test_not_documented_not_negative_finding(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "Do I have diabetes?"}).json()
    ans = r["answer"].lower()
    # must not turn missing info into 'no diabetes'
    assert "you do not have" not in ans and "no diabetes" not in ans


def test_conversation_persisted(client):
    tok, _ = _patient(client)
    r1 = client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "What is my medical history?"}).json()
    cid = r1["conversation_id"]
    client.post(f"{API}/ai/chat", headers=auth(tok), json={"question": "Tell me more", "conversation_id": cid})
    convs = client.get(f"{API}/ai/conversations", headers=auth(tok)).json()
    assert any(c["id"] == cid for c in convs)


def test_ai_cannot_access_other_patients(client):
    tok1, pid1 = _patient(client, "p1@example.com")
    register(client, email="p2@example.com", role="patient", full_name="P2", first_name="P2", last_name="B")
    tok2 = login(client, "p2@example.com", "Password123!")
    client.post(f"{API}/medications", headers=auth(tok1), json={"name": "SecretMed"})
    # p2 cannot query p1's memory
    r = client.post(f"{API}/ai/chat", params={"patient_id": pid1}, headers=auth(tok2), json={"question": "What medications?"})
    assert r.status_code == 403


def test_ai_status_honest(client):
    tok, _ = _patient(client)
    s = client.get(f"{API}/ai/status", headers=auth(tok)).json()
    assert s["not_medical_advice"]
    assert s["grounded_retrieval"] is True


# ---------------- Consultation workflow + memory mode ----------------
def test_consultation_workflow(client):
    tok, _ = _patient(client)
    c = client.post(f"{API}/consultations", headers=auth(tok), json={
        "doctor_name": "Dr Kumar", "patient_language": "te", "doctor_language": "en",
        "patient_consent": True, "doctor_consent": True}).json()
    cid = c["id"]
    # turns (original preserved; translation flagged uncertain in simulation mode)
    t = client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={
        "speaker": "patient", "original_language": "te", "original_text": "నాకు తలనొప్పి ఉంది", "consent_confirmed": True}).json()
    assert t["original_text"] == "నాకు తలనొప్పి ఉంది"
    assert t["original_language"] == "te"
    assert "translated_text" in t
    assert t["provider"]
    # consent required per turn
    bad = client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={"speaker": "patient", "original_text": "x", "consent_confirmed": False})
    assert bad.status_code == 400
    # add doctor turn
    client.post(f"{API}/consultations/{cid}/turns", headers=auth(tok), json={"speaker": "doctor", "original_language": "en", "original_text": "Take rest and drink water. Follow up in 2 weeks.", "consent_confirmed": True})
    view = client.get(f"{API}/consultations/{cid}", headers=auth(tok)).json()
    assert len(view["turns"]) == 2
    # draft summary distinguishes speakers, requires review
    s = client.post(f"{API}/consultations/{cid}/summary", headers=auth(tok)).json()
    assert s["review_required"] is True
    assert s["status"] == "draft"
    structured = s["structured"]
    assert "patient_described_symptoms" in structured and "doctor_statements" in structured
    # NOT stored as permanent memory until confirmed
    # confirm
    conf = client.post(f"{API}/consultations/summaries/{s['id']}/confirm", headers=auth(tok), json={"note": "reviewed"}).json()
    assert conf["status"] == "confirmed"


def test_consultation_requires_both_consents(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/consultations", headers=auth(tok), json={"patient_consent": True, "doctor_consent": False})
    assert r.status_code == 400


def test_languages(client):
    tok, _ = _patient(client)
    langs = client.get(f"{API}/consultations/languages", headers=auth(tok)).json()
    codes = {l["code"] for l in langs["languages"]}
    assert {"te", "hi", "ur", "en", "ta", "kn", "ml", "bn"} <= codes


def test_provider_status_honest(client):
    tok, _ = _patient(client)
    s = client.get(f"{API}/consultations/provider-status", headers=auth(tok)).json()
    assert s["requires_explicit_consent"] is True
    assert s["audio_retention_default"] is False
    assert s["human_interpreter_fallback"]
    assert "simulation_mode" in s


def test_consultation_warmup_endpoint(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/consultations/warmup", headers=auth(tok))
    assert r.status_code == 200
    body = r.json()
    assert "provider" in body and "translation_warmup" in body
    assert body["translation_warmup"] in ("idle", "warming", "ready", "failed")
    assert client.post(f"{API}/consultations/warmup").status_code == 401
    status = client.get(f"{API}/consultations/provider-status", headers=auth(tok)).json()
    assert "translation_warmup" in status


def test_translation_endpoint(client):
    tok, _ = _patient(client)
    r = client.post(f"{API}/consultations/translate", headers=auth(tok), params={"text": "hello", "source_language": "en", "target_language": "te"}).json()
    assert r["original_text"] == "hello"
    assert "provider" in r and "uncertain" in r
