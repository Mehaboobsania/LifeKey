"""Administrator endpoints.

System configuration, user management, platform ops, security events.
Admins do NOT automatically get unrestricted access to private medical records.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.db import engine, get_db
from app.core.rbac import Principal, require_admin
from app.models import AuditEvent, User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
def list_users(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(principal)
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "is_active": u.is_active,
             "created_at": u.created_at.isoformat()} for u in users]


@router.post("/users/{user_id}/active")
def set_active(user_id: str, active: bool, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(principal)
    u = db.get(User, user_id)
    if not u:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="User not found.")
    u.is_active = active
    db.commit()
    return {"id": u.id, "is_active": u.is_active}


@router.get("/system-health")
def system_health(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(principal)
    try:
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"database": db_ok, "database_url_scheme": settings.DATABASE_URL.split(":")[0],
            "app_env": settings.APP_ENV, "ai_provider": settings.AI_PROVIDER, "ocr_engine": settings.OCR_ENGINE,
            "note": "Admins monitor health; private medical records require explicit consent."}


@router.get("/security-events")
def security_events(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(principal)
    events = (db.query(AuditEvent)
              .filter(AuditEvent.action.in_(["login_failed", "emergency_access_denied", "emergency_access_granted", "consent_revoked", "data_deletion_requested"]))
              .order_by(AuditEvent.created_at.desc()).limit(200).all())
    return [{"id": e.id, "action": e.action, "actor_role": e.actor_role, "resource_type": e.resource_type,
             "success": e.success, "created_at": e.created_at.isoformat(), "metadata": e.event_metadata} for e in events]


@router.put("/integrations/{name}")
def upsert_integration(name: str, enabled: bool | None = None, provider: str | None = None, sandbox: bool | None = None,
                       config: dict | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    """Admin manages system configuration. NON-secret config only; secrets stay in env."""
    require_admin(principal)
    from app.models import IntegrationConfig

    row = db.query(IntegrationConfig).filter(IntegrationConfig.name == name).first()
    if not row:
        row = IntegrationConfig(name=name, provider=provider or "", sandbox=True if sandbox is None else sandbox, config={}, status="not_configured")
        db.add(row)
    if enabled is not None:
        row.enabled = enabled
    if provider is not None:
        row.provider = provider
    if sandbox is not None:
        row.sandbox = sandbox
    if config is not None:
        # reject obvious secret keys
        safe = {k: v for k, v in config.items() if not any(s in k.lower() for s in ("secret", "key", "password", "token"))}
        row.config = safe
    row.status = "configured" if row.enabled else "not_configured"
    db.commit(); db.refresh(row)
    return {"name": row.name, "enabled": row.enabled, "provider": row.provider, "sandbox": row.sandbox, "status": row.status, "config": row.config}


@router.get("/integrations")
def list_integrations(principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(principal)
    from app.models import IntegrationConfig

    rows = db.query(IntegrationConfig).all()
    return [{"name": r.name, "provider": r.provider, "enabled": r.enabled, "sandbox": r.sandbox, "status": r.status, "config": r.config} for r in rows]


@router.get("/config")
def system_config(principal: Principal = Depends(get_current_user)):
    require_admin(principal)
    # NON-secret configuration only; secrets never returned
    return {
        "app_env": settings.APP_ENV, "ai_provider": settings.AI_PROVIDER, "ocr_engine": settings.OCR_ENGINE,
        "speech_provider": settings.SPEECH_PROVIDER, "translation_provider": settings.TRANSLATION_PROVIDER,
        "abdm_provider": settings.ABDM_PROVIDER, "lab_provider": settings.LAB_PROVIDER, "email_provider": settings.EMAIL_PROVIDER,
        "rate_limit_per_minute": settings.RATE_LIMIT_PER_MINUTE, "emergency_session_ttl_minutes": settings.EMERGENCY_SESSION_TTL_MINUTES,
        "note": "Secrets (keys/passwords) are read from environment and never exposed via API.",
    }
