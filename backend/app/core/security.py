"""Password hashing (Argon2) and JWT / refresh token cryptographic utilities."""

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from uuid import UUID
import uuid

import jwt

from pwdlib import PasswordHash

from app.core.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.core.exceptions import AuthenticationError

_password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not hashed_password or hashed_password.startswith("!"):
        return False
    try:
        return _password_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


def create_access_token(user_id: UUID, email: str) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, ttl_seconds)."""
    ttl_seconds = ACCESS_TOKEN_EXPIRE_MINUTES * 60
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token, ttl_seconds


def decode_access_token(token: str) -> dict[str, object]:
    """Decode and validate an access JWT, raising AuthenticationError on failure."""
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Access token expired", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid access token", code="invalid_token") from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise AuthenticationError("Invalid access token claims", code="invalid_token")
    return payload


def generate_refresh_token() -> tuple[str, str, datetime]:
    """Generate an opaque refresh token, its SHA-256 hash, and UTC expiry."""
    raw_token = secrets.token_urlsafe(48)
    token_hash = hash_refresh_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=REFRESH_TOKEN_EXPIRE_DAYS
    )
    return raw_token, token_hash, expires_at


def hash_refresh_token(raw_token: str) -> str:
    """Return SHA-256 hex digest so plaintext refresh tokens are never persisted."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
