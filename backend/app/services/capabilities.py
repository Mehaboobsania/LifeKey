"""Honest, machine-readable capability report.

Every subsystem reports what is ACTUALLY available in this deployment:
  - "real_local"   : genuinely functional locally (offline, no external key)
  - "configured"   : external provider configured with credentials
  - "demo"         : clearly-labelled synthetic implementation
  - "unavailable"  : not installed / not configured; features degrade honestly
No secrets are exposed. Safe to call without authentication.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.embeddings import local_embedding
from app.ai.provider import provider_name as ai_provider_name
from app.core.config import settings
from app.document_processing.ocr import ocr_capabilities
from app.integrations.abdm import get_abdm_provider
from app.integrations.lab import get_lab_provider
from app.integrations.mailer import delivery_mode, outbox_files, smtp_configured
from app.speech.speech_providers import speech_capabilities
from app.speech.translation import translation_capabilities


def _db_status(db: Session) -> dict:
    try:
        db.execute(text("SELECT 1"))
        dialect = settings.DATABASE_URL.split(":", 1)[0]
        return {"status": "configured", "dialect": dialect, "reachable": True,
                "detail": "Database reachable."}
    except Exception as exc:  # noqa: BLE001
        return {"status": "unavailable", "dialect": "unknown", "reachable": False,
                "detail": f"Database unreachable ({type(exc).__name__})."}


def _ai_status() -> dict:
    provider = ai_provider_name()
    if provider == "local":
        return {
            "status": "real_local",
            "provider": "local_grounded_retrieval",
            "detail": "Answers are assembled from retrieved record evidence (no generative model). "
                      "Set AI_PROVIDER=openai|anthropic|local_llm for generative drafting.",
        }
    return {"status": "configured", "provider": provider,
            "detail": "External/self-hosted LLM configured; answers remain grounded in retrieved evidence."}


def _ocr_status() -> dict:
    caps = ocr_capabilities()
    engines = [name for name in ("rapidocr", "easyocr", "tesseract", "paddleocr") if caps.get(name)]
    if engines:
        return {
            "status": "real_local",
            "engines": engines,
            "pdf_rasteriser": caps["pdf_rasteriser"],
            "languages": caps["languages"],
            "detail": "Local OCR is installed and used for images + scanned PDFs.",
        }
    return {
        "status": "unavailable",
        "engines": [],
        "pdf_rasteriser": caps["pdf_rasteriser"],
        "detail": "No OCR engine installed. Install backend/requirements-local-ai.txt. "
                  "Text-based PDFs still work; nothing is fabricated.",
        "remediation": "pip install -r backend/requirements-local-ai.txt",
    }


def _translation_status() -> dict:
    caps = translation_capabilities()
    engine = caps["effective"]
    if engine in ("argos_local", "nllb_local"):
        return {"status": "real_local", **caps,
                "detail": "Real offline machine translation is available on this host."}
    if engine in ("azure", "google", "openai"):
        return {"status": "configured", **caps,
                "detail": f"Cloud translation configured ({engine})."}
    if engine == "local_simulation":
        return {"status": "demo", **caps,
                "detail": "Explicit simulation mode. Translation is NOT performed."}
    return {
        "status": "unavailable", **caps,
        "detail": "No real translation engine available. Original text is returned unchanged.",
        "remediation": "pip install -r backend/requirements-local-ai.txt (offline Argos models) "
                       "or configure a cloud provider.",
    }


def _speech_status() -> dict:
    caps = speech_capabilities()
    engine = caps["effective"]
    if engine == "faster_whisper_local":
        return {"status": "real_local", **caps,
                "detail": "Offline Whisper transcription is available (model downloads on first use)."}
    if engine in ("openai", "azure"):
        return {"status": "configured", **caps, "detail": f"Cloud speech configured ({engine})."}
    return {
        "status": "demo" if engine == "local_simulation" else "unavailable",
        **caps,
        "detail": "No server speech engine installed. The browser Web Speech API may still work; "
                  "otherwise supply text.",
        "remediation": "pip install -r backend/requirements-local-ai.txt",
    }


def _email_status() -> dict:
    mode = delivery_mode()
    if mode == "smtp":
        return {"status": "configured", "mode": "smtp", "detail": "Outbound email via SMTP."}
    return {
        "status": "demo",
        "mode": "outbox",
        "outbox_files": len(outbox_files()),
        "detail": "Emails are written to a local outbox, not sent. Configure SMTP for real delivery.",
        "remediation": "Set EMAIL_DELIVERY=smtp and SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD/SMTP_FROM.",
    }


def build_capabilities(db: Session) -> dict:
    abdm = get_abdm_provider()
    abdm_status = abdm.status()
    abdm_state = "demo" if abdm.name == "sandbox_mock" else "configured"
    lab = get_lab_provider()

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "app": {"name": settings.APP_NAME, "environment": settings.APP_ENV,
                "api_prefix": settings.API_V1_PREFIX},
        "database": _db_status(db),
        "storage": {
            "status": "real_local" if settings.STORAGE_BACKEND == "local" else "configured",
            "backend": settings.STORAGE_BACKEND,
            "at_rest_encryption": bool(settings.STORAGE_ENCRYPTION_KEY),
            "detail": "Original uploads are stored and integrity-hashed; encryption at rest "
                      "requires STORAGE_ENCRYPTION_KEY.",
        },
        "ai": {**_ai_status(), "embeddings": settings.EMBEDDING_PROVIDER,
               "embedding_dimensions": len(local_embedding("probe"))},
        "ocr": _ocr_status(),
        "translation": _translation_status(),
        "speech": _speech_status(),
        "tts": {"status": "real_local" if settings.TTS_PROVIDER == "browser" else "configured",
                "provider": settings.TTS_PROVIDER,
                "detail": "Browser speech synthesis runs on the user's device when available."},
        "email": _email_status(),
        "abdm": {
            "status": abdm_state,
            "provider": abdm.name,
            **abdm_status,
            "detail": (
                "Synthetic ABDM sandbox mock. Real ABDM/ABHA exchange requires NHA HIU/HIP "
                "registration, client credentials, callbacks, consent artefacts and FHIR encryption. "
                "No real ABDM patient data is fetched in this deployment."
            ),
            "remediation": "Complete NHA registration, then set ABDM_PROVIDER=abdm_sandbox and credentials.",
        },
        "laboratory": {"status": "demo" if getattr(lab, "name", "") == "demo" else "configured",
                       "provider": getattr(lab, "name", "unknown"), **lab.status()},
        "background_jobs": {
            "status": "configured" if settings.ENABLE_BACKGROUND_JOBS else "real_local",
            "enabled": settings.ENABLE_BACKGROUND_JOBS,
            "detail": "Processing runs inline unless ENABLE_BACKGROUND_JOBS is enabled.",
        },
        "smtp_configured": smtp_configured(),
        "limits": {
            "max_upload_bytes": settings.MAX_UPLOAD_BYTES,
            "max_audio_upload_bytes": settings.MAX_AUDIO_UPLOAD_BYTES,
            "translation_max_chars": settings.TRANSLATION_MAX_CHARS,
        },
    }
