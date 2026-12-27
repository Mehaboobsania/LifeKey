"""LIFEKEY FastAPI application."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ensure tables exist (Alembic migrations are authoritative in production)
    try:
        init_db()
    except Exception:
        pass
    from app.core.db import SessionLocal
    from app.services.seed import seed_if_empty

    db = SessionLocal()
    try:
        if settings.APP_ENV == "development":
            seed_if_empty(db)
    except Exception:
        db.rollback()
    finally:
        db.close()

    # Preload cached offline NLLB in its isolated worker so the first translation
    # does not stall. Skip when a loopback/local LLM is configured: NLLB's worker
    # uses ~3.5 GB RAM and is started on demand, then stopped before an LLM call.
    # Never downloads from this warmup; failures are ignored.
    if (
        settings.LOCAL_MODEL_WARMUP
        and settings.AI_PROVIDER.strip().lower() != "local_llm"
        and settings.TRANSLATION_PROVIDER.strip().lower() in ("auto", "nllb_local", "argos_local")
    ):
        import threading

        def _warm_local_models() -> None:
            try:
                from app.speech import translation as tr

                if tr.provider_name() == "nllb_local":
                    tr.warmup_nllb()
            except Exception:
                pass

        threading.Thread(target=_warm_local_models, name="lifekey-model-warmup", daemon=True).start()
    yield


app = FastAPI(
    title="LIFEKEY",
    description="Patient-owned AI-powered lifelong medical memory platform. "
                "Provides information from a patient's own records only; NOT medical advice, diagnosis, or a substitute for a clinician.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-XSS-Protection"] = "0"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
    response.headers["Permissions-Policy"] = "microphone=(self), camera=(self), geolocation=(), payment=()"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(Exception)
async def safe_errors(request: Request, exc: Exception):  # noqa: ANN001
    # Log the real error server-side; never leak internals to the client.
    import logging

    logging.getLogger("lifekey").exception("Unhandled error on %s %s", request.method, request.url.path)
    resp = JSONResponse(status_code=500, content={"detail": "An internal error occurred. Please try again."})
    # Without CORS headers a browser hides this 500 behind a generic
    # "Failed to fetch" — add them for allowed origins so the real message shows.
    origin = request.headers.get("origin")
    if origin and origin in settings.cors_origins:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Credentials"] = "true"
        resp.headers["Vary"] = "Origin"
    return resp


# ---- routers ----
from app.api.routers import (  # noqa: E402
    admin, ai, analytics, audit, auth, conflicts, consent, consultations, doctor,
    documents, emergency, events, export, family, integrations, patients, sharing,
    locations, memory_extra, caretasks, system,
)

PREFIX = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=PREFIX)
app.include_router(patients.router, prefix=PREFIX)
app.include_router(documents.router, prefix=PREFIX)
app.include_router(events.router, prefix=PREFIX)
app.include_router(consent.router, prefix=PREFIX)
app.include_router(emergency.router, prefix=PREFIX)
app.include_router(consultations.router, prefix=PREFIX)
app.include_router(ai.router, prefix=PREFIX)
app.include_router(conflicts.router, prefix=PREFIX)
app.include_router(analytics.router, prefix=PREFIX)
app.include_router(audit.router, prefix=PREFIX)
app.include_router(family.router, prefix=PREFIX)
app.include_router(doctor.router, prefix=PREFIX)
app.include_router(integrations.router, prefix=PREFIX)
app.include_router(export.router, prefix=PREFIX)
app.include_router(admin.router, prefix=PREFIX)
app.include_router(sharing.router, prefix=PREFIX)
app.include_router(locations.router, prefix=PREFIX)
app.include_router(memory_extra.router, prefix=PREFIX)
app.include_router(caretasks.router, prefix=PREFIX)
app.include_router(system.router, prefix=PREFIX)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.APP_ENV, "name": "LIFEKEY"}


@app.get("/", tags=["system"])
def root():
    return {"name": "LIFEKEY", "docs": "/docs", "health": "/health", "api": PREFIX,
            "notice": "Information from your own records; not medical advice."}



