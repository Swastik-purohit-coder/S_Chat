"""Conversation CRUD, pagination, and ownership service."""

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import OLLAMA_MODEL
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.conversation import Conversation
from app.models.message import Message


def derive_title(prompt: str) -> str:
    """Derive a concise conversation title from the initial prompt."""
    cleaned = " ".join(prompt.split()).strip()
    if not cleaned:
        return "New Chat"
    return f"{cleaned[:44].rstrip()}..." if len(cleaned) > 44 else cleaned


def list_conversations(
    db: Session,
    user_id: UUID,
    *,
    search: str | None = None,
    include_archived: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Conversation], int]:
    """List paginated conversations belonging to a user."""
    filters = [Conversation.user_id == user_id]
    if not include_archived:
        filters.append(Conversation.is_archived.is_(False))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        msg_match = (
            select(Message.id)
            .where(
                Message.conversation_id == Conversation.id,
                Message.content.ilike(pattern),
            )
            .exists()
        )
        filters.append(or_(Conversation.title.ilike(pattern), msg_match))

    total = db.scalar(select(func.count(Conversation.id)).where(*filters)) or 0
    items = list(
        db.scalars(
            select(Conversation)
            .where(*filters)
            .order_by(Conversation.is_pinned.desc(), Conversation.updated_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return items, int(total)


def create_conversation(
    db: Session,
    user_id: UUID,
    *,
    title: str = "New Chat",
    model: str | None = None,
    system_prompt: str | None = None,
) -> Conversation:
    """Create and persist a new conversation."""
    conversation = Conversation(
        user_id=user_id,
        title=title.strip() or "New Chat",
        model=(model or OLLAMA_MODEL).strip(),
        system_prompt=system_prompt.strip() if system_prompt else None,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def get_owned_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
) -> Conversation:
    """Fetch a conversation and enforce ownership."""
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise NotFoundError("Conversation not found.")
    if conversation.user_id != user_id:
        raise ForbiddenError("You do not have access to this conversation.")
    return conversation


def get_conversation_with_messages(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
    *,
    limit: int = 100,
    offset: int = 0,
) -> tuple[Conversation, list[Message], int]:
    """Fetch an owned conversation together with its paginated ordered messages."""
    conversation = get_owned_conversation(db, user_id, conversation_id)
    total_messages = (
        db.scalar(
            select(func.count(Message.id)).where(
                Message.conversation_id == conversation.id
            )
        )
        or 0
    )
    messages = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation.id)
            .order_by(Message.sequence_num.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return conversation, messages, int(total_messages)


def update_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
    *,
    title: str | None = None,
    is_pinned: bool | None = None,
    is_archived: bool | None = None,
    system_prompt: str | None = None,
) -> Conversation:
    """Update mutable metadata fields on an owned conversation."""
    conversation = get_owned_conversation(db, user_id, conversation_id)

    if title is not None:
        cleaned = title.strip()
        if cleaned:
            conversation.title = cleaned
    if is_pinned is not None:
        conversation.is_pinned = is_pinned
    if is_archived is not None:
        conversation.is_archived = is_archived
    if system_prompt is not None:
        conversation.system_prompt = system_prompt.strip() or None

    db.commit()
    db.refresh(conversation)
    return conversation


def delete_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
) -> None:
    """Delete an owned conversation and cascade its messages."""
    conversation = get_owned_conversation(db, user_id, conversation_id)
    db.delete(conversation)
    db.commit()
