"""Protected chat completion, streaming, and regeneration routes."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.controllers.chat_controller import (
    process_chat,
    regenerate_chat,
    stream_chat,
)
from app.core.database import get_db
from app.models.user import User
from app.routes.dependencies import get_current_user
from app.schemas.chat_schema import ChatRequest, ChatResponse, RegenerateRequest

router = APIRouter(
    prefix="/api/v1/chat",
    tags=["AI Chat"],
)


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await process_chat(db, current_user.id, request)


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await stream_chat(db, current_user.id, request, http_request)


@router.post("/regenerate")
async def chat_regenerate(
    request: RegenerateRequest,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await regenerate_chat(db, current_user.id, request, http_request)
