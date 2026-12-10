"""Refresh token issuance, rotation, and revocation. Tokens hashed at rest."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import RefreshToken, User


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_refresh_token(db: Session, user: User, *, ip: str = "", user_agent: str = "") -> tuple[str, RefreshToken]:
    raw = secrets.token_urlsafe(48)
    rt = RefreshToken(
        user_id=user.id, token_hash=_hash(raw),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        ip_address=ip, user_agent=user_agent[:255],
    )
    db.add(rt); db.flush()
    return raw, rt


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def rotate_refresh_token(db: Session, raw_token: str, *, ip: str = "", user_agent: str = "") -> tuple[User, str] | None:
    """Validate + rotate. Returns (user, new_raw_refresh) or None. Old token revoked."""
    h = _hash(raw_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == h).first()
    if not rt or rt.revoked_at is not None:
        return None
    if _aware(rt.expires_at) and _aware(rt.expires_at) < datetime.now(timezone.utc):
        return None
    user = db.get(User, rt.user_id)
    if not user or not user.is_active:
        return None
    # revoke old, issue new (rotation)
    rt.revoked_at = datetime.now(timezone.utc)
    new_raw, new_rt = issue_refresh_token(db, user, ip=ip, user_agent=user_agent)
    rt.replaced_by_id = new_rt.id
    db.flush()
    return user, new_raw


def revoke_refresh_token(db: Session, raw_token: str) -> bool:
    h = _hash(raw_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == h).first()
    if not rt or rt.revoked_at is not None:
        return False
    rt.revoked_at = datetime.now(timezone.utc); db.flush()
    return True


def revoke_all_for_user(db: Session, user_id: str) -> int:
    now = datetime.now(timezone.utc)
    q = db.query(RefreshToken).filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
    n = 0
    for rt in q.all():
        rt.revoked_at = now; n += 1
    db.flush()
    return n


def issue_password_reset(db: Session, user: User, ttl_minutes: int = 30) -> str:
    raw = secrets.token_urlsafe(48)
    from app.models import PasswordResetToken

    rec = PasswordResetToken(user_id=user.id, token_hash=_hash(raw),
                             expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes))
    db.add(rec); db.flush()
    return raw


def reset_password(db: Session, raw_token: str, new_password: str) -> bool:
    from app.models import PasswordResetToken
    from app.core.security import hash_password

    rec = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == _hash(raw_token)).first()
    if not rec or rec.used_at is not None:
        return False
    if _aware(rec.expires_at) and _aware(rec.expires_at) < datetime.now(timezone.utc):
        return False
    user = db.get(User, rec.user_id)
    if not user:
        return False
    user.hashed_password = hash_password(new_password)
    rec.used_at = datetime.now(timezone.utc)
    # revoke existing refresh tokens on password change
    revoke_all_for_user(db, user.id)
    db.flush()
    return True
