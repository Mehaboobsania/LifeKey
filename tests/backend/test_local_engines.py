"""Real local engine plumbing + honest fallbacks (no network, no model downloads)."""
from __future__ import annotations

import io

from conftest import API, auth, register

from app.core.config import settings
from app.document_processing.ocr import run_ocr
from app.integrations import mailer
from app.speech.translation import TranslationResult, translate


# --------------------------------------------------------------------------- #
# Capability report
# --------------------------------------------------------------------------- #
def test_capabilities_report_is_honest_and_secret_free(client):
    r = client.get(f"{API}/system/capabilities")
    assert r.status_code == 200
    body = r.json()
    for key in ("database", "storage", "ai", "ocr", "translation", "speech", "email", "abdm", "laboratory"):
        assert key in body
    # ABDM is explicitly a demo; no real-connectivity claim.
    assert body["abdm"]["status"] == "demo"
    assert "NHA" in body["abdm"]["detail"]
    # Simulation provider must be labelled "demo" and never claim translation works.
    assert body["translation"]["status"] == "demo"
    # No secret values leak.
    text = r.text
    assert settings.SECRET_KEY not in text
    assert "OPENAI_API_KEY" not in text


def test_capabilities_public_without_auth(client):
    assert client.get(f"{API}/system/capabilities").status_code == 200


# --------------------------------------------------------------------------- #
# Translation selection / honest fallback
# --------------------------------------------------------------------------- #
def test_translation_reports_unavailable_instead_of_pretending(monkeypatch):
    monkeypatch.setattr(settings, "TRANSLATION_PROVIDER", "auto")
    monkeypatch.setattr(settings, "AZURE_SPEECH_KEY", "")
    monkeypatch.setattr(settings, "GOOGLE_TRANSLATE_API_KEY", "")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    import app.speech.translation as tr

    monkeypatch.setattr(tr, "_argos_installed", lambda: False)
    monkeypatch.setattr(tr, "_nllb_weights_present", lambda: False)

    result = translate("I have a headache", "en", "hi")
    assert result.provider == "unavailable"
    assert result.uncertain is True
    assert result.translated_text == "I have a headache"  # unchanged, never invented
    assert "NOT produced" in result.note


def test_translation_uses_real_engine_when_available(monkeypatch):
    monkeypatch.setattr(settings, "TRANSLATION_PROVIDER", "auto")
    import app.speech.translation as tr

    monkeypatch.setattr(tr, "_argos_installed", lambda: True)
    monkeypatch.setattr(
        tr, "_argos_translate",
        lambda text, src, tgt: TranslationResult(text, "मुझे सिरदर्द है", src, tgt, "argos_local", 0.8, False),
    )
    result = translate("I have a headache", "en", "hi")
    assert result.provider == "argos_local"
    assert result.translated_text == "मुझे सिरदर्द है"
    assert result.uncertain is False


def test_romanized_indic_input_is_flagged_not_silently_echoed(monkeypatch):
    """'naaku thala noppi' typed as Telugu must not come back as a 'successful' translation."""
    monkeypatch.setattr(settings, "TRANSLATION_PROVIDER", "auto")
    import app.speech.translation as tr

    monkeypatch.setattr(tr, "_argos_installed", lambda: False)
    monkeypatch.setattr(tr, "_nllb_weights_present", lambda: True)
    called = {"nllb": False}
    monkeypatch.setattr(tr, "_nllb_local_translate", lambda *a, **k: called.__setitem__("nllb", True) or TranslationResult("x", "x", "te", "en", "nllb_local", 0.75, False))

    result = translate("naaku thala noppi undhi. endhuku?", "te", "en")
    assert called["nllb"] is False  # never sent to NLLB (it would echo it unchanged)
    assert result.translated_text == "naaku thala noppi undhi. endhuku?"
    assert result.uncertain is True
    assert result.confidence < 0.5
    assert "script" in result.note.lower()

    # Native-script Telugu is NOT flagged and goes to the engine.
    tr.looks_romanized_ok = tr.looks_romanized("\u0c28\u0c3e\u0c15\u0c41 \u0c24\u0c32\u0c28\u0c4a\u0c2a\u0c4d\u0c2a\u0c3f", "te")
    assert tr.looks_romanized_ok is False


def test_translation_same_language_is_passthrough():
    result = translate("metformin 500 mg", "en", "en")
    assert result.translated_text == "metformin 500 mg"
    assert result.confidence == 1.0


# --------------------------------------------------------------------------- #
# OCR fallback never fabricates text
# --------------------------------------------------------------------------- #
def test_ocr_unsupported_mime_returns_honest_fallback():
    result = run_ocr(b"not-an-image", "text/plain")
    assert result.text == ""
    assert result.needs_review is True
    assert result.engine == "local_fallback"


def test_ocr_corrupt_image_does_not_invent_text():
    result = run_ocr(b"\x89PNG\r\n\x1a\nbroken", "image/png")
    assert result.text == ""
    assert result.needs_review is True


# --------------------------------------------------------------------------- #
# Outbound email: outbox vs SMTP failure
# --------------------------------------------------------------------------- #
def test_email_outbox_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_DELIVERY", "outbox")
    monkeypatch.setattr(settings, "EMAIL_OUTBOX_DIR", str(tmp_path))
    result = mailer.send_email("patient@example.com", "Reset", "body text")
    assert result.delivered is False
    assert result.mode == "outbox"
    assert result.outbox_path and tmp_path.exists()
    assert "body text" in open(result.outbox_path, encoding="utf-8").read()


def test_email_smtp_failure_falls_back_honestly(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_DELIVERY", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.invalid")
    monkeypatch.setattr(settings, "SMTP_FROM", "LIFEKEY <no-reply@lifekey.local>")
    monkeypatch.setattr(settings, "EMAIL_OUTBOX_DIR", str(tmp_path))
    monkeypatch.setattr(mailer.smtplib, "SMTP", lambda *a, **k: (_ for _ in ()).throw(OSError("no route")))
    result = mailer.send_email("patient@example.com", "Reset", "body")
    assert result.delivered is False
    assert "SMTP delivery failed" in result.detail


# --------------------------------------------------------------------------- #
# Password reset now reports real delivery mode
# --------------------------------------------------------------------------- #
def test_forgot_password_reports_delivery_mode(client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_OUTBOX_DIR", str(tmp_path))
    register(client, email="reset@example.com", password="Password123!", role="patient")
    body = client.post(f"{API}/auth/forgot-password", json={"email": "reset@example.com"}).json()
    assert body["delivery"] in ("outbox", "smtp")
    assert "demo_reset_token" in body  # non-production only


# --------------------------------------------------------------------------- #
# Speech endpoint: consent required, audio not retained, honest fallback
# --------------------------------------------------------------------------- #
def test_transcribe_requires_consent(client):
    register(client, email="speech@example.com", password="Password123!", role="patient")
    token = client.post(f"{API}/auth/login", json={"email": "speech@example.com", "password": "Password123!"}).json()["access_token"]
    r = client.post(
        f"{API}/consultations/transcribe",
        files={"file": ("a.wav", io.BytesIO(b"RIFF0000WAVE"), "audio/wav")},
        data={"language": "en", "consent_confirmed": "false"},
        headers=auth(token),
    )
    assert r.status_code == 400
    assert "consent" in r.json()["detail"].lower()


def test_transcribe_honest_when_no_engine(client):
    register(client, email="speech2@example.com", password="Password123!", role="patient")
    token = client.post(f"{API}/auth/login", json={"email": "speech2@example.com", "password": "Password123!"}).json()["access_token"]
    r = client.post(
        f"{API}/consultations/transcribe",
        files={"file": ("a.wav", io.BytesIO(b"RIFF0000WAVE"), "audio/wav")},
        data={"language": "en", "consent_confirmed": "true"},
        headers=auth(token),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["audio_retained"] is False
    if body["provider"] == "local_simulation":
        assert body["text"] == ""
        assert body["uncertain"] is True
