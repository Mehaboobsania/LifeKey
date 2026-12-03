"""Authentication endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit
from app.core.db import get_db
from app.core.ratelimit import client_ip
from app.core.rbac import Principal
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

