"""Chat orchestration and database persistence service."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import (
    CHAT_MAX_CONTEXT_CHARS,
    CHAT_MAX_CONTEXT_MESSAGES,
    OLLAMA_MODEL,
)
from app.core.database import SessionLocal
from app.core.exceptions import AppException, NotFoundError
from app.models.base import utc_now
from app.models.conversation import Conversation
from app.models.message import Message, MessageRole, MessageStatus
from app.schemas.chat_schema import ChatRequest, RegenerateRequest
from app.services.conversation_service import derive_title, get_owned_conversation

DEFAULT_SYSTEM_PROMPT = (
    "You are S_Chat, a helpful AI assistant. "
    "Provide clear, direct, accurate answers and clean, well-structured code when requested."
)
MAX_CONTEXT_MESSAGES = CHAT_MAX_CONTEXT_MESSAGES
MAX_CONTEXT_CHARS = CHAT_MAX_CONTEXT_CHARS


@dataclass
class PreparedChatTurn:
    """Persisted IDs and prompt context ready for Ollama generation."""

    conversation_id: UUID
    user_message_id: UUID
    assistant_message_id: UUID
    ollama_messages: list[dict[str, str]]
    auto_title: str | None = None


def _build_ollama_context(
    *,
    system_prompt: str | None,
    prior_messages: list[tuple[str, str]],
    current_user_message: str,
) -> list[dict[str, str]]:
    sys_text = (
        system_prompt.strip()
        if system_prompt and system_prompt.strip()
        else DEFAULT_SYSTEM_PROMPT
    )
    context: list[dict[str, str]] = [{"role": "system", "content": sys_text}]

    # Keep the most recent turns that fit within both message and char budgets
    # so prompt evaluation remains bounded on CPU-only Ollama instances.
    remaining_chars = max(500, MAX_CONTEXT_CHARS - len(sys_text) - len(current_user_message))
    selected_history: list[dict[str, str]] = []
    for role, content in reversed(prior_messages[-MAX_CONTEXT_MESSAGES:]):
        if role not in ("user", "assistant") or not content.strip():
            continue
        if len(content) > remaining_chars and selected_history:
            break
        trimmed = (
            content
            if len(content) <= remaining_chars
            else f"...[earlier context trimmed]\n{content[-remaining_chars:]}"
        )
        selected_history.append({"role": role, "content": trimmed})
        remaining_chars -= len(trimmed)
        if remaining_chars <= 0:
            break

    selected_history.reverse()
    context.extend(selected_history)
    context.append({"role": "user", "content": current_user_message})
    return context


def prepare_chat_turn(
    db: Session,
    user_id: UUID,
    request: ChatRequest,
) -> PreparedChatTurn:
    """Persist the user turn and assistant placeholder before streaming starts."""
    if request.conversation_id is not None:
        conversation = get_owned_conversation(db, user_id, request.conversation_id)
        if request.system_prompt and request.system_prompt.strip():
            conversation.system_prompt = request.system_prompt.strip()
    else:
        conversation = Conversation(
            user_id=user_id,
            title=derive_title(request.message),
            model=OLLAMA_MODEL,
            system_prompt=(
                request.system_prompt.strip()
                if request.system_prompt and request.system_prompt.strip()
                else None
            ),
        )
        db.add(conversation)
        db.flush()

    max_seq = (
        db.scalar(
            select(func.coalesce(func.max(Message.sequence_num), 0)).where(
                Message.conversation_id == conversation.id
            )
        )
        or 0
    )

    if max_seq > 0:
        db_history = db.execute(
            select(Message.role, Message.content)
            .where(
                Message.conversation_id == conversation.id,
                Message.status == MessageStatus.COMPLETED.value,
                Message.role.in_(
                    [MessageRole.USER.value, MessageRole.ASSISTANT.value]
                ),
            )
            .order_by(Message.sequence_num.asc())
        ).all()
        prior_pairs = [(r, c) for r, c in db_history]
    else:
        prior_pairs = [
            (item.role, item.content)
            for item in request.history
            if item.role in ("user", "assistant") and item.content.strip()
        ]

    user_msg = Message(
        conversation_id=conversation.id,
        sequence_num=max_seq + 1,
        role=MessageRole.USER.value,
        content=request.message,
        status=MessageStatus.COMPLETED.value,
    )
    assistant_msg = Message(
        conversation_id=conversation.id,
        sequence_num=max_seq + 2,
        role=MessageRole.ASSISTANT.value,
        content="",
        thinking_content=None,
        model=conversation.model or OLLAMA_MODEL,
        status=MessageStatus.STREAMING.value,
    )
    db.add_all([user_msg, assistant_msg])
    db.flush()
    assistant_msg.parent_id = user_msg.id

    auto_title: str | None = None
    if conversation.title == "New Chat" and max_seq == 0:
        auto_title = derive_title(request.message)
        conversation.title = auto_title

    conversation.updated_at = utc_now()
    db.commit()

    ollama_messages = _build_ollama_context(
        system_prompt=conversation.system_prompt,
        prior_messages=prior_pairs,
        current_user_message=request.message,
    )

    return PreparedChatTurn(
        conversation_id=conversation.id,
        user_message_id=user_msg.id,
        assistant_message_id=assistant_msg.id,
        ollama_messages=ollama_messages,
        auto_title=auto_title,
    )


def prepare_regenerate_turn(
    db: Session,
    user_id: UUID,
    request: RegenerateRequest,
) -> PreparedChatTurn:
    """Reset the target assistant turn and rebuild context without duplicating user turns."""
    conversation = get_owned_conversation(db, user_id, request.conversation_id)

    if request.message_id is not None:
        target_assistant = db.scalar(
            select(Message).where(
                Message.id == request.message_id,
                Message.conversation_id == conversation.id,
                Message.role == MessageRole.ASSISTANT.value,
            )
        )
    else:
        target_assistant = db.scalar(
            select(Message)
            .where(
                Message.conversation_id == conversation.id,
                Message.role == MessageRole.ASSISTANT.value,
            )
            .order_by(Message.sequence_num.desc())
        )

    if target_assistant is None:
        raise NotFoundError("Assistant message to regenerate was not found.")

    preceding_user = db.scalar(
        select(Message)
        .where(
            Message.conversation_id == conversation.id,
            Message.role == MessageRole.USER.value,
            Message.sequence_num < target_assistant.sequence_num,
        )
        .order_by(Message.sequence_num.desc())
    )
    if preceding_user is None:
        raise AppException(
            "Cannot regenerate because no preceding user message exists.",
            code="invalid_regenerate_state",
        )

    prior_rows = db.execute(
        select(Message.role, Message.content)
        .where(
            Message.conversation_id == conversation.id,
            Message.sequence_num < preceding_user.sequence_num,
            Message.status == MessageStatus.COMPLETED.value,
            Message.role.in_([MessageRole.USER.value, MessageRole.ASSISTANT.value]),
        )
        .order_by(Message.sequence_num.asc())
    ).all()

    target_assistant.content = ""
    target_assistant.thinking_content = None
    target_assistant.status = MessageStatus.STREAMING.value
    target_assistant.error_message = None
    target_assistant.prompt_tokens = None
    target_assistant.completion_tokens = None
    target_assistant.model = conversation.model or OLLAMA_MODEL
    target_assistant.parent_id = preceding_user.id
    conversation.updated_at = utc_now()
    db.commit()

    ollama_messages = _build_ollama_context(
        system_prompt=conversation.system_prompt,
        prior_messages=[(r, c) for r, c in prior_rows],
        current_user_message=preceding_user.content,
    )

    return PreparedChatTurn(
        conversation_id=conversation.id,
        user_message_id=preceding_user.id,
        assistant_message_id=target_assistant.id,
        ollama_messages=ollama_messages,
    )


def finalize_assistant_message(
    conversation_id: UUID,
    assistant_message_id: UUID,
    *,
    content: str,
    thinking_content: str | None,
    status: MessageStatus,
    error_message: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> None:
    """Persist the completed/stopped/errored assistant output in a short transaction."""
    if SessionLocal is None:
        return

    with SessionLocal() as db:
        msg = db.get(Message, assistant_message_id)
        if msg is not None:
            msg.content = content
            msg.thinking_content = thinking_content or None
            msg.status = status.value
            msg.error_message = error_message
            msg.prompt_tokens = prompt_tokens
            msg.completion_tokens = completion_tokens
        conv = db.get(Conversation, conversation_id)
        if conv is not None:
            conv.updated_at = utc_now()
        db.commit()
