"""Application configuration loaded from environment variables.

No secrets are hardcoded. See `.env.example` at the repository root.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---
    APP_NAME: str = "LIFEKEY"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    FRONTEND_URL: str = "http://localhost:3000"
    # Phone-reachable address encoded in emergency QR codes + links. Examples:
    #   http://192.168.1.20:3000  (same Wi-Fi)   https://abc123.trycloudflare.com (tunnel)
    # Empty = auto-detect the LAN address / use the non-loopback request origin.
    PUBLIC_BASE_URL: str = ""

    # --- Security ---
    SECRET_KEY: str = "change-me-in-production-use-a-long-random-string"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_HASH_SCHEME: str = "bcrypt"
    QR_TOKEN_BYTES: int = 32
    EMERGENCY_SESSION_TTL_MINUTES: int = 15
    EMERGENCY_PIN_MAX_ATTEMPTS: int = 5
    EMERGENCY_PIN_LOCK_MINUTES: int = 15
    SHARING_LINK_DEFAULT_TTL_HOURS: int = 72
    RATE_LIMIT_PER_MINUTE: int = 120
    EMERGENCY_RATE_LIMIT_PER_MINUTE: int = 20
    MAX_UPLOAD_BYTES: int = 25 * 1024 * 1024  # 25 MB
    ALLOWED_UPLOAD_EXTENSIONS: str = ".pdf,.jpg,.jpeg,.png"
    ALLOWED_UPLOAD_MIME: str = "application/pdf,image/jpeg,image/png"

    # --- Database ---
    DATABASE_URL: str = "sqlite:///" + str(ROOT_DIR / "storage" / "lifekey.db")
    # Example PostgreSQL:
    # DATABASE_URL=postgresql+psycopg://lifekey:lifekey@localhost:5432/lifekey
    DB_ECHO: bool = False

    # --- File storage ---
    STORAGE_BACKEND: str = "local"  # local | s3 (adapter)
    STORAGE_DIR: str = str(ROOT_DIR / "storage" / "files")
    STORAGE_ENCRYPTION_KEY: str = ""  # optional at-rest key for local adapter

    # --- AI / LLM provider ---
    AI_PROVIDER: str = "local"  # local | openai | anthropic | local_llm (OpenAI-compatible local server, e.g. Ollama)
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4o-mini"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-3-5-haiku-latest"
    LOCAL_LLM_BASE_URL: str = ""  # e.g. http://localhost:11434/v1 (Ollama)
    LOCAL_LLM_MODEL: str = "llama3.1"
    NOTIFY_EMAIL_ENABLED: bool = False  # send in-app notifications by email too (requires SMTP)
    EMBEDDING_PROVIDER: str = "local"  # local | openai
    RAG_TOP_K: int = 6
    RAG_MAX_CONTEXT_CHARS: int = 12000

    # --- OCR ---
    OCR_ENGINE: str = "auto"  # auto | rapidocr | easyocr | tesseract | paddle | local
    TESSERACT_CMD: str = "tesseract"
    OCR_LANGUAGES: str = "eng"
    # easyocr language codes, e.g. "en,hi,te" (only used by the easyocr engine)
    OCR_EASYOCR_LANGUAGES: str = "en"
    PDF_OCR_DPI: int = 200
    PDF_OCR_MAX_PAGES: int = 12

    # --- Speech / translation ---
    # auto = best genuinely available engine (local offline first, then configured cloud)
    SPEECH_PROVIDER: str = "auto"  # auto | faster_whisper_local | azure | openai | local_simulation
    TRANSLATION_PROVIDER: str = "auto"  # auto | argos_local | nllb_local | azure | google | openai | local_simulation
    TTS_PROVIDER: str = "browser"  # browser | azure | google | openai | local_simulation
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = ""
    GOOGLE_CLOUD_PROJECT: str = ""
    GOOGLE_TRANSLATE_API_KEY: str = ""
    WHISPER_MODEL: str = "small"  # tiny | base | small | medium | large-v3
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    NLLB_MODEL: str = "facebook/nllb-200-distilled-600M"
    TRANSLATION_AUTO_DOWNLOAD_MODELS: bool = True
    LOCAL_MODEL_WARMUP: bool = True  # preload cached NLLB in its isolated worker at startup (skipped when AI_PROVIDER=local_llm)
    TRANSLATION_MAX_CHARS: int = 2000
    AUDIO_RETENTION_DEFAULT: bool = False
    AUDIO_RETENTION_DAYS: int = 30
    MAX_AUDIO_UPLOAD_BYTES: int = 15 * 1024 * 1024

    # --- Background jobs ---
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    ENABLE_BACKGROUND_JOBS: bool = False  # processing runs inline by default

    # --- Email ingestion adapter ---
    EMAIL_PROVIDER: str = "local_import"  # local_import | imap | graph (future)
    EMAIL_IMAP_HOST: str = ""
    EMAIL_IMAP_USER: str = ""
    EMAIL_IMAP_PASSWORD: str = ""

    # --- Outbound email (password reset, notifications) ---
    EMAIL_DELIVERY: str = "outbox"  # smtp | outbox
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "LIFEKEY <no-reply@lifekey.local>"
    SMTP_STARTTLS: bool = True
    EMAIL_OUTBOX_DIR: str = str(ROOT_DIR / "storage" / "outbox")

    # --- ABDM / ABHA integration ---
    ABDM_PROVIDER: str = "sandbox_mock"  # sandbox_mock | abdm_sandbox | abdm_production
    ABDM_BASE_URL: str = "https://abhasandbox.abdm.gov.in"
    ABDM_CLIENT_ID: str = ""
    ABDM_CLIENT_SECRET: str = ""
    ABDM_HIP_ID: str = ""
    ABDM_CM_ID: str = "sbx"

    # --- Diagnostic laboratory integration ---
    LAB_PROVIDER: str = "demo"  # demo | custom
    LAB_API_BASE_URL: str = ""
    LAB_API_KEY: str = ""

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.BACKEND_CORS_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_upload_extensions(self) -> set[str]:
        return {e.strip().lower() for e in self.ALLOWED_UPLOAD_EXTENSIONS.split(",") if e.strip()}

    @property
    def allowed_upload_mime(self) -> set[str]:
        return {m.strip().lower() for m in self.ALLOWED_UPLOAD_MIME.split(",") if m.strip()}

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
