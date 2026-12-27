"""Authentication endpoints."""
from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.db import get_db
from app.core.ratelimit import client_ip
from app.core.rbac import Principal
from app.models import User
from app.core.security import create_access_token
from app.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserOut
from app.services.auth import authenticate, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201, dependencies=[Depends(rate_limit)])
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    try:
        user = register_user(
            db, email=payload.email, password=payload.password, full_name=payload.full_name,
            role=payload.role, preferred_language=payload.preferred_language,
            agree_terms=payload.agree_terms,
            first_name=payload.first_name or payload.full_name.split(" ")[0],
            last_name=payload.last_name or (payload.full_name.split(" ")[-1] if " " in payload.full_name else ""),
            date_of_birth=payload.date_of_birth,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit)])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = authenticate(db, email=payload.email, password=payload.password,
                        ip=client_ip(request), user_agent=request.headers.get("user-agent", ""))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    db.commit()
    token = create_access_token(user.id, user.role)
    refresh_raw = None
    try:
        from app.services.tokens import issue_refresh_token

        refresh_raw, _ = issue_refresh_token(db, user, ip=client_ip(request), user_agent=request.headers.get("user-agent", ""))
        db.commit()
    except Exception:
        db.rollback()
    return TokenResponse(access_token=token, role=user.role, user_id=user.id, full_name=user.full_name, refresh_token=refresh_raw)


@router.get("/me", response_model=UserOut)
def me(principal: Principal = Depends(get_current_user)):
    return principal.user


@router.get("/roles")
def roles():
    from app.models import ALL_ROLES

    return {"roles": ALL_ROLES}


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(rate_limit)])
def refresh(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    from app.core.security import create_access_token as _cat
    from app.services.tokens import rotate_refresh_token

    result = rotate_refresh_token(db, payload.refresh_token, ip=client_ip(request), user_agent=request.headers.get("user-agent", ""))
    if not result:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid, expired, or revoked refresh token.")
    user, new_raw = result
    db.commit()
    access = _cat(user.id, user.role)
    return TokenResponse(access_token=access, role=user.role, user_id=user.id, full_name=user.full_name, refresh_token=new_raw)


@router.post("/logout")
def logout(payload: RefreshRequest | None = None, principal: Principal = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.tokens import revoke_refresh_token

    if payload and payload.refresh_token:
        revoke_refresh_token(db, payload.refresh_token)
    db.commit()
    return {"status": "logged_out", "note": "Refresh token revoked; access token expires shortly."}



class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@router.post("/forgot-password", dependencies=[Depends(rate_limit)])
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Request a reset. Always returns a generic response (no account enumeration)."""
    from app.core.config import settings
    from app.integrations.mailer import send_email
    from app.services.tokens import issue_password_reset

    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    demo_token = None
    delivery_mode = "not_sent"
    if user and user.is_active:
        raw = issue_password_reset(db, user)
        db.commit()
        from app.core.urls import effective_frontend_url

        reset_link = f"{effective_frontend_url().rstrip('/')}/reset-password?token={raw}"
        result = send_email(
            user.email,
            "Reset your LIFEKEY password",
            (
                "A password reset was requested for your LIFEKEY account.\n\n"
                f"Open this link within 30 minutes:\n{reset_link}\n\n"
                "If you did not request this, ignore this email; your password is unchanged.\n"
                "LIFEKEY will never ask for your password by email."
            ),
        )
        delivery_mode = result.mode
        # Local/demo convenience only. Never return the token in production.
        if settings.APP_ENV.strip().lower() != "production":
            demo_token = raw
    body = {
        "status": "if an account exists, a reset link has been sent",
        "note": "generic response; no account enumeration.",
        "delivery": delivery_mode,
    }
    if demo_token:
        body["demo_reset_token"] = demo_token  # local demonstration only
        body["reset_url"] = f"/reset-password?token={demo_token}"
    return body


@router.post("/reset-password", dependencies=[Depends(rate_limit)])
def reset_password_endpoint(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    from app.services.tokens import reset_password

    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    ok = reset_password(db, payload.token, payload.new_password)
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid, expired, or already-used reset token.")
    db.commit()
    return {"status": "password_reset", "note": "All existing sessions revoked; log in with your new password."}


