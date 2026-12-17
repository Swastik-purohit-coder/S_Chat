"""HTTP controller for conversation CRUD endpoints."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.schemas.conversation_schema import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationUpdate,
    MessageResponse,
    PaginatedConversations,
)
from app.services import conversation_service


def list_user_conversations(
    db: Session,
    user_id: UUID,
    *,
    search: str | None = None,
    include_archived: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> PaginatedConversations:
    items, total = conversation_service.list_conversations(
        db,
        user_id,
        search=search,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    return PaginatedConversations(
        items=[ConversationSummary.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_user_conversation(
    db: Session,
    user_id: UUID,
    payload: ConversationCreate,
) -> ConversationSummary:
    conv = conversation_service.create_conversation(
        db,
        user_id,
        title=payload.title,
        model=payload.model,
        system_prompt=payload.system_prompt,
    )
    return ConversationSummary.model_validate(conv)


def get_user_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
    *,
    limit: int = 100,
    offset: int = 0,
) -> ConversationDetail:
    conv, messages, total_messages = (
        conversation_service.get_conversation_with_messages(
            db,
            user_id,
            conversation_id,
            limit=limit,
            offset=offset,
        )
    )
    summary = ConversationSummary.model_validate(conv)
    return ConversationDetail(
        **summary.model_dump(),
        messages=[MessageResponse.model_validate(m) for m in messages],
        total_messages=total_messages,
    )


def update_user_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
    payload: ConversationUpdate,
) -> ConversationSummary:
    conv = conversation_service.update_conversation(
        db,
        user_id,
        conversation_id,
        title=payload.title,
        is_pinned=payload.is_pinned,
        is_archived=payload.is_archived,
        system_prompt=payload.system_prompt,
    )
    return ConversationSummary.model_validate(conv)


def delete_user_conversation(
    db: Session,
    user_id: UUID,
    conversation_id: UUID,
) -> dict[str, object]:
    conversation_service.delete_conversation(db, user_id, conversation_id)
    return {"success": True, "deleted_id": str(conversation_id)}
