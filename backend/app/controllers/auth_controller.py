"""HTTP controller for authentication and profile endpoints."""

from typing import Literal, cast

from fastapi import Request, Response
from sqlalchemy.orm import Session

from app.core.config import (
    COOKIE_SAMESITE,
    COOKIE_SECURE,
    REFRESH_COOKIE_NAME,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.models.user import User
from app.schemas.auth_schema import (
    AuthTokenResponse,
    LoginRequest,
    LogoutResponse,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    UserResponse,
)
from app.services import auth_service

_COOKIE_MAX_AGE = REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
_SameSiteType = Literal["lax", "strict", "none"]
_SAMESITE: _SameSiteType = (
    cast(_SameSiteType, COOKIE_SAMESITE)
    if COOKIE_SAMESITE in ("lax", "strict", "none")
    else "lax"
)


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        max_age=_COOKIE_MAX_AGE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=_SAMESITE,
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=_SAMESITE,
        path="/",
    )


def register(
    db: Session,
    payload: RegisterRequest,
    response: Response,
) -> AuthTokenResponse:
    user, access_token, expires_in, raw_refresh = auth_service.register_user(
        db,
        email=payload.email,
        display_name=payload.display_name,
        password=payload.password,
    )
    _set_refresh_cookie(response, raw_refresh)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


def login(
    db: Session,
    payload: LoginRequest,
    response: Response,
) -> AuthTokenResponse:
    user, access_token, expires_in, raw_refresh = auth_service.authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
    )
    _set_refresh_cookie(response, raw_refresh)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


def refresh(
    db: Session,
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
) -> AuthTokenResponse:
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME) or (
        payload.refresh_token if payload else None
    )
    user, access_token, expires_in, new_raw_refresh = auth_service.refresh_session(
        db, raw_token
    )
    _set_refresh_cookie(response, new_raw_refresh)
    return AuthTokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


def logout(
    db: Session,
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
) -> LogoutResponse:
    raw_token = request.cookies.get(REFRESH_COOKIE_NAME) or (
        payload.refresh_token if payload else None
    )
    auth_service.logout_session(db, raw_token)
    _clear_refresh_cookie(response)
    return LogoutResponse(success=True, message="Logged out successfully.")


def get_me(current_user: User) -> UserResponse:
    return UserResponse.model_validate(current_user)


def update_me(
    db: Session,
    current_user: User,
    payload: ProfileUpdateRequest,
) -> UserResponse:
    updated = auth_service.update_user_profile(
        db,
        current_user,
        display_name=payload.display_name,
        preferences=payload.preferences,
    )
    return UserResponse.model_validate(updated)
