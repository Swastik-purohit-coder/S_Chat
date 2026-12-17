"""Pydantic schemas for chat completion, streaming, and regeneration."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ChatMessageItem(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=20000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    conversation_id: UUID | None = None
    history: list[ChatMessageItem] = Field(default_factory=list, max_length=40)
    system_prompt: str | None = Field(default=None, max_length=4000)


class RegenerateRequest(BaseModel):
    conversation_id: UUID
    message_id: UUID | None = None


class ChatResponse(BaseModel):
    success: bool
    reply: str
    conversation_id: UUID | None = None
    user_message_id: UUID | None = None
    assistant_message_id: UUID | None = None
