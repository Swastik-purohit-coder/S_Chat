"""Authentication service: registration, login, JWT & refresh token rotation."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import RefreshToken, User


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _issue_tokens(
    db: Session, user: User
) -> tuple[str, int, str]:
    access_token, expires_in = create_access_token(user.id, user.email)
    raw_refresh, token_hash, expires_at = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
    )
    db.commit()
    db.refresh(user)
    return access_token, expires_in, raw_refresh


def register_user(
    db: Session,
    *,
    email: str,
    display_name: str,
    password: str,
) -> tuple[User, str, int, str]:
    """Register a new user with Argon2 password hashing and issue initial tokens."""
    normalized_email = _normalize_email(email)
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        email=normalized_email,
        display_name=display_name.strip(),
        hashed_password=hash_password(password),
        plan="Free",
        is_active=True,
        preferences={"theme": "dark"},
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    access_token, expires_in, raw_refresh = _issue_tokens(db, user)
    return user, access_token, expires_in, raw_refresh


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
) -> tuple[User, str, int, str]:
    """Verify credentials and issue new access + refresh tokens."""
    normalized_email = _normalize_email(email)
    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationError("Account is disabled.", code="account_disabled")

    access_token, expires_in, raw_refresh = _issue_tokens(db, user)
    return user, access_token, expires_in, raw_refresh


def refresh_session(
    db: Session,
    raw_refresh_token: str | None,
) -> tuple[User, str, int, str]:
    """Validate and rotate a refresh token, returning fresh access + refresh tokens."""
    if not raw_refresh_token or not raw_refresh_token.strip():
        raise AuthenticationError("Refresh token is missing.", code="missing_refresh_token")

    token_hash = hash_refresh_token(raw_refresh_token.strip())
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if record is None:
        raise AuthenticationError("Invalid refresh session.", code="invalid_refresh_token")

    now = datetime.now(timezone.utc)
    if record.revoked_at is not None:
        # Token reuse detected: revoke all active sessions for this user.
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == record.user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.commit()
        raise AuthenticationError("Refresh token has been revoked.", code="revoked_refresh_token")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        record.revoked_at = now
        db.commit()
        raise AuthenticationError("Refresh session expired.", code="expired_refresh_token")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("User account is inactive.", code="account_disabled")

    # Rotate: revoke old token and issue a fresh pair.
    record.revoked_at = now
    access_token, expires_in, new_raw_refresh = _issue_tokens(db, user)
    return user, access_token, expires_in, new_raw_refresh


def logout_session(db: Session, raw_refresh_token: str | None) -> None:
    """Revoke the provided refresh token if present."""
    if not raw_refresh_token or not raw_refresh_token.strip():
        return
    token_hash = hash_refresh_token(raw_refresh_token.strip())
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(timezone.utc)
        db.commit()


def get_active_user_by_id(db: Session, user_id: UUID) -> User:
    """Fetch an active user by UUID or raise AuthenticationError."""
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Authenticated user not found or inactive.")
    return user


def update_user_profile(
    db: Session,
    user: User,
    *,
    display_name: str | None = None,
    preferences: dict[str, object] | None = None,
) -> User:
    """Update editable profile fields for the authenticated user."""
    if display_name is not None:
        cleaned = display_name.strip()
        if cleaned:
            user.display_name = cleaned
    if preferences is not None:
        merged = dict(user.preferences or {})
        merged.update(preferences)
        user.preferences = merged

    db.commit()
    db.refresh(user)
    return user
