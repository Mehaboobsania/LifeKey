"""FastAPI dependencies: authentication + rate limiting."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.ratelimit import RateLimiter, RedisRateLimiter, client_ip
from app.core.rbac import Principal, authenticate_token

def _make_limiter(max_per_minute: int):
    try:
        return RedisRateLimiter(max_per_minute, settings.REDIS_URL)
    except Exception:
        return RateLimiter(max_per_minute)


oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login", auto_error=False)

_rate_limiter = _make_limiter(settings.RATE_LIMIT_PER_MINUTE)
_emergency_limiter = _make_limiter(settings.EMERGENCY_RATE_LIMIT_PER_MINUTE)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    token: str | None = Depends(oauth2_scheme),
) -> Principal:
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated.", headers={"WWW-Authenticate": "Bearer"})
    user = authenticate_token(db, token)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.", headers={"WWW-Authenticate": "Bearer"})
    return Principal(user)


def rate_limit(request: Request) -> None:
    _rate_limiter.check(client_ip(request))


def emergency_rate_limit(request: Request) -> None:
    _emergency_limiter.check("emergency:" + client_ip(request))


def db_session(db: Session = Depends(get_db)) -> Session:
    return db


