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

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.embeddings import local_embedding
from app.ai.provider import provider_name as ai_provider_name
from app.core.config import settings
from app.core.urls import public_url_status
from app.document_processing.ocr import ocr_capabilities
from app.document_processing.storage import storage_encryption_status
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


def _local_llm_reachable(base_url: str) -> bool:
    """Cheap reachability probe for an OpenAI-compatible local LLM server."""
    try:
        import httpx

        resp = httpx.get(base_url.rstrip("/") + "/models", timeout=2.0)
        return resp.status_code == 200
    except Exception:
        return False


def _ai_status() -> dict:
    provider = ai_provider_name()
    if provider == "local":
        return {
            "status": "real_local",
            "provider": "local_grounded_retrieval",
            "generative": False,
            "detail": "Answers are assembled from retrieved record evidence (no generative model). "
                      "Set AI_PROVIDER=openai|anthropic|local_llm for generative drafting.",
        }
    if provider == "local_llm":
        base = settings.LOCAL_LLM_BASE_URL
        reachable = _local_llm_reachable(base)
        if reachable:
            return {
                "status": "real_local",
                "provider": "local_llm",
                "model": settings.LOCAL_LLM_MODEL,
                "endpoint": base,
                "reachable": True,
                "generative": True,
                "detail": f"Self-hosted generative LLM reachable at {base} (model: {settings.LOCAL_LLM_MODEL}). "
                          "Answers are generated only from retrieved record evidence; local grounded retrieval "
                          "is used automatically if the model becomes unreachable.",
            }
        return {
            "status": "unavailable",
            "provider": "local_llm",
            "model": settings.LOCAL_LLM_MODEL,
            "endpoint": base,
            "reachable": False,
            "generative": True,
            "detail": "AI_PROVIDER=local_llm is configured but the local OpenAI-compatible model server "
                      "is not reachable; answers fall back to local grounded retrieval.",
            "remediation": f"Start the local model server at {base} (e.g. 'ollama serve' with model "
                           f"'{settings.LOCAL_LLM_MODEL}') or fix LOCAL_LLM_BASE_URL/LOCAL_LLM_MODEL.",
        }
    return {"status": "configured", "provider": provider, "generative": True,
            "detail": "External/self-hosted LLM configured; answers remain grounded in retrieved evidence."}


def _ocr_status() -> dict:
    caps = ocr_capabilities()
    engines = [name for name in ("rapidocr", "easyocr", "tesseract", "paddleocr") if caps.get(name)]
    if engines:
        if caps["pdf_rasteriser"]:
            detail = "Local OCR is installed and used for images + scanned PDFs."
        else:
            detail = ("Local OCR is installed and used for images. pypdfium2 is not installed, so "
                      "scanned PDFs cannot be rasterised; text-based PDFs still work.")
        return {
            "status": "real_local",
            "engines": engines,
            "pdf_rasteriser": caps["pdf_rasteriser"],
            "languages": caps["languages"],
            "detail": detail,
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
        return {"status": "configured", "mode": "smtp",
                "detail": f"Outbound email is delivered via SMTP ({settings.SMTP_HOST}:{settings.SMTP_PORT})."}
    wants_smtp = settings.EMAIL_DELIVERY.strip().lower() == "smtp"
    detail = "Emails are written to a local outbox, not sent. Configure SMTP for real delivery."
    if wants_smtp and not smtp_configured():
        detail = ("EMAIL_DELIVERY=smtp is set but SMTP_HOST/SMTP_FROM are incomplete; "
                  "falling back to the local outbox (not sent).")
    return {
        "status": "demo",
        "mode": "outbox",
        "outbox_files": len(outbox_files()),
        "detail": detail,
        "remediation": "Set EMAIL_DELIVERY=smtp and SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD/SMTP_FROM.",
    }


def _storage_status() -> dict:
    enc = storage_encryption_status()
    backend = settings.STORAGE_BACKEND
    if enc["enabled"]:
        return {
            "status": "real_local" if backend == "local" else "configured",
            "backend": backend,
            "at_rest_encryption": True,
            "encryption_key_valid": True,
            "detail": "Original uploads are stored, integrity-hashed and encrypted at rest (Fernet) "
                      "with STORAGE_ENCRYPTION_KEY; downloads decrypt transparently for authorised users.",
        }
    if enc["configured"] and not enc["valid"]:
        return {
            "status": "unavailable",
            "backend": backend,
            "at_rest_encryption": False,
            "encryption_key_valid": False,
            "detail": "STORAGE_ENCRYPTION_KEY is set but is not a valid Fernet key, so new uploads "
                      "will be rejected until it is fixed. Nothing is silently stored unencrypted.",
            "remediation": "Generate a valid key with: python -c \"from cryptography.fernet import Fernet; "
                           "print(Fernet.generate_key().decode())\" and set STORAGE_ENCRYPTION_KEY to it.",
        }
    return {
        "status": "real_local" if backend == "local" else "configured",
        "backend": backend,
        "at_rest_encryption": False,
        "encryption_key_valid": False,
        "detail": "Original uploads are stored and integrity-hashed; encryption at rest "
                  "requires STORAGE_ENCRYPTION_KEY.",
        "remediation": "Optional: set STORAGE_ENCRYPTION_KEY to a Fernet key to encrypt stored uploads at rest.",
    }


def build_capabilities(db: Session, request: Request | None = None) -> dict:
    abdm = get_abdm_provider()
    abdm_status = abdm.status()
    if abdm.name == "sandbox_mock":
        abdm_state = "demo"
        abdm_detail = (
            "Synthetic ABDM sandbox mock. Real ABDM/ABHA exchange requires NHA HIU/HIP "
            "registration, client credentials, callbacks, consent artefacts and FHIR encryption. "
            "No real ABDM patient data is fetched in this deployment."
        )
        abdm_remediation = "Complete NHA registration, then set ABDM_PROVIDER=abdm_sandbox and credentials."
    elif abdm_status.get("configured"):
        abdm_state = "configured"
        abdm_detail = ("ABDM adapter credentials are configured, but connectivity is NOT verified in this build. "
                       "Real exchange also requires callbacks, consent artefacts and FHIR encryption.")
        abdm_remediation = "Verify NHA sandbox access, callback URLs, consent artefact handling and FHIR keyMaterial decryption."
    else:
        abdm_state = "unavailable"
        abdm_detail = "ABDM_PROVIDER requests real ABDM, but ABDM_CLIENT_ID/ABDM_CLIENT_SECRET/ABDM_BASE_URL are missing."
        abdm_remediation = "Set ABDM_CLIENT_ID, ABDM_CLIENT_SECRET, ABDM_BASE_URL (and ABDM_HIP_ID/ABDM_CM_ID as issued by NHA)."

    lab = get_lab_provider()
    lab_status = lab.status()
    if getattr(lab, "name", "") == "demo":
        laboratory = {
            "status": "demo",
            "provider": "demo",
            **lab_status,
            "detail": "Synthetic demonstration lab provider; direct laboratory API sync is NOT connected. "
                      "Manual lab entries and uploaded lab reports are still real stored records.",
            "remediation": "Set LAB_PROVIDER=custom with LAB_API_BASE_URL and LAB_API_KEY for an authorised lab API.",
        }
    elif lab_status.get("configured"):
        laboratory = {
            "status": "configured",
            "provider": getattr(lab, "name", "unknown"),
            **lab_status,
            "detail": "Authorised custom laboratory API configured; results are fetched from the configured endpoint.",
        }
    else:
        laboratory = {
            "status": "unavailable",
            "provider": getattr(lab, "name", "unknown"),
            **lab_status,
            "detail": "LAB_PROVIDER=custom is set but LAB_API_BASE_URL/LAB_API_KEY are missing.",
            "remediation": "Set LAB_API_BASE_URL and LAB_API_KEY, or use LAB_PROVIDER=demo for the labelled synthetic provider.",
        }

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "app": {"name": settings.APP_NAME, "environment": settings.APP_ENV,
                "api_prefix": settings.API_V1_PREFIX},
        "database": _db_status(db),
        "storage": _storage_status(),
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
            "detail": abdm_detail,
            "remediation": abdm_remediation,
        },
        "laboratory": laboratory,
        "public_url": public_url_status(request),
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
