"""FastAPI route dependencies for authentication."""

from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthenticationError
from app.core.security import decode_access_token
from app.models.user import User
from app.services import auth_service

_bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Require a valid Bearer access JWT and return the active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer access token.")

    payload = decode_access_token(credentials.credentials)
    raw_sub = str(payload.get("sub") or "")
    try:
        user_id = UUID(raw_sub)
    except ValueError as exc:
        raise AuthenticationError("Invalid token subject.", code="invalid_token") from exc

    return auth_service.get_active_user_by_id(db, user_id)
