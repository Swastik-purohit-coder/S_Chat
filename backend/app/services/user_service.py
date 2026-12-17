"""User lookup helper service."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.user import User


def get_user_by_id(db: Session, user_id: UUID) -> User:
    """Return user by UUID or raise NotFoundError."""
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user
