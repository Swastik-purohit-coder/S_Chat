"""Protected conversation management REST routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.controllers import conversation_controller
from app.core.database import get_db
from app.models.user import User
from app.routes.dependencies import get_current_user
from app.schemas.conversation_schema import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationUpdate,
    PaginatedConversations,
)

router = APIRouter(
    prefix="/api/v1/conversations",
    tags=["Conversations"],
)


@router.get("/", response_model=PaginatedConversations)
def list_conversations(
    search: str | None = Query(default=None, max_length=200),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_controller.list_user_conversations(
        db,
        current_user.id,
        search=search,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )


@router.post("/", response_model=ConversationSummary, status_code=201)
def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_controller.create_user_conversation(
        db, current_user.id, payload
    )


@router.get("/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_controller.get_user_conversation(
        db,
        current_user.id,
        conversation_id,
        limit=limit,
        offset=offset,
    )


@router.patch("/{conversation_id}", response_model=ConversationSummary)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_controller.update_user_conversation(
        db,
        current_user.id,
        conversation_id,
        payload,
    )


@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return conversation_controller.delete_user_conversation(
        db, current_user.id, conversation_id
    )
