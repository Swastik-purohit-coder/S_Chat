"""Pydantic schemas for conversations and persisted messages."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    parent_id: UUID | None = None
    sequence_num: int
    role: str
    content: str
    thinking_content: str | None = None
    model: str | None = None
    status: str
    error_message: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    created_at: datetime


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    model: str
    system_prompt: str | None = None
    is_pinned: bool
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageResponse]
    total_messages: int


class ConversationCreate(BaseModel):
    title: str = Field(default="New Chat", min_length=1, max_length=255)
    model: str | None = Field(default=None, max_length=120)
    system_prompt: str | None = Field(default=None, max_length=4000)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    is_pinned: bool | None = None
    is_archived: bool | None = None
    system_prompt: str | None = Field(default=None, max_length=4000)


class PaginatedConversations(BaseModel):
    items: list[ConversationSummary]
    total: int
    limit: int
    offset: int
