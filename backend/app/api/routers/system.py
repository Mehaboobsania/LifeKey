"""System-level status endpoints: health + honest capability report."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.services.capabilities import build_capabilities

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/capabilities")
def capabilities(request: Request, db: Session = Depends(get_db)):
    """Public, secret-free report of what actually works in this deployment."""
    return build_capabilities(db, request)


@router.get("/version")
def version():
    return {"name": settings.APP_NAME, "version": "1.1.0", "environment": settings.APP_ENV}
