"""Background jobs (Celery-compatible). Optional.

Processing runs INLINE by default (ENABLE_BACKGROUND_JOBS=false) so no worker is
required for local runs. When ENABLE_BACKGROUND_JOBS=true and Redis + a Celery
worker are running, `process_document_task` can be used.

Worker (example):
    celery -A app.tasks worker --loglevel=INFO
"""
from __future__ import annotations

try:
    from celery import Celery  # type: ignore

    from app.core.config import settings

    celery_app = Celery("lifekey", broker=settings.CELERY_BROKER_URL, backend=settings.REDIS_URL)

    @celery_app.task(name="lifekey.process_document")
    def process_document_task(document_id: str) -> dict:  # pragma: no cover - requires worker
        from app.core.db import SessionLocal
        from app.models import MedicalDocument
        from app.services.documents import process_document

        db = SessionLocal()
        try:
            doc = db.get(MedicalDocument, document_id)
            if not doc:
                return {"ok": False, "error": "not found"}
            process_document(db, doc)
            db.commit()
            return {"ok": True, "document_id": document_id}
        finally:
            db.close()

except Exception:  # celery not installed; inline processing used
    celery_app = None  # type: ignore
