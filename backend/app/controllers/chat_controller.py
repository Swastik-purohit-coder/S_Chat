"""HTTP controller for authenticated chat completion, SSE streaming, and regeneration."""

import json
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import OLLAMA_MODEL
from app.models.message import MessageStatus
from app.schemas.chat_schema import ChatRequest, RegenerateRequest
from app.services import chat_service
from app.services.ai_service import (
    AIProviderError,
    generate_ai_response,
    stream_ai_response,
)


def _format_sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _as_int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


async def _stream_prepared_turn(
    prepared: chat_service.PreparedChatTurn,
    http_request: Request,
) -> StreamingResponse:
    async def event_generator():
        meta_payload: dict[str, object] = {
            "model": OLLAMA_MODEL,
            "conversation_id": str(prepared.conversation_id),
            "user_message_id": str(prepared.user_message_id),
            "assistant_message_id": str(prepared.assistant_message_id),
        }
        if prepared.auto_title:
            meta_payload["title"] = prepared.auto_title
        yield _format_sse("meta", meta_payload)

        content_parts: list[str] = []
        thinking_parts: list[str] = []
        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        final_status = MessageStatus.COMPLETED
        error_message: str | None = None

        try:
            async for event in stream_ai_response(prepared.ollama_messages):
                if await http_request.is_disconnected():
                    final_status = MessageStatus.STOPPED
                    break

                event_type = str(event["type"])
                if event_type == "thinking":
                    delta = str(event["delta"])
                    thinking_parts.append(delta)
                    yield _format_sse("thinking", {"delta": delta})
                elif event_type == "delta":
                    delta = str(event["delta"])
                    content_parts.append(delta)
                    yield _format_sse("delta", {"delta": delta})
                elif event_type == "done":
                    prompt_tokens = _as_int(event.get("prompt_tokens"))
                    completion_tokens = _as_int(event.get("completion_tokens"))
                    yield _format_sse(
                        "done",
                        {
                            "status": "completed",
                            "conversation_id": str(prepared.conversation_id),
                            "message_id": str(prepared.assistant_message_id),
                            "prompt_tokens": prompt_tokens,
                            "completion_tokens": completion_tokens,
                        },
                    )
        except AIProviderError as error:
            final_status = MessageStatus.ERROR
            error_message = str(error)
            yield _format_sse(
                "error",
                {
                    "code": "ai_provider_error",
                    "status_code": error.status_code,
                    "message": error_message,
                },
            )
        except Exception:
            final_status = MessageStatus.ERROR
            error_message = "Unexpected error while streaming AI response."
            yield _format_sse(
                "error",
                {
                    "code": "internal_error",
                    "status_code": 500,
                    "message": error_message,
                },
            )
        finally:
            await run_in_threadpool(
                chat_service.finalize_assistant_message,
                prepared.conversation_id,
                prepared.assistant_message_id,
                content="".join(content_parts),
                thinking_content="".join(thinking_parts) or None,
                status=final_status,
                error_message=error_message,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def process_chat(
    db: Session, user_id: UUID, request: ChatRequest
) -> dict[str, object]:
    prepared = await run_in_threadpool(
        chat_service.prepare_chat_turn, db, user_id, request
    )
    try:
        reply = await generate_ai_response(prepared.ollama_messages)
        await run_in_threadpool(
            chat_service.finalize_assistant_message,
            prepared.conversation_id,
            prepared.assistant_message_id,
            content=reply,
            thinking_content=None,
            status=MessageStatus.COMPLETED,
        )
        return {
            "success": True,
            "reply": reply,
            "conversation_id": prepared.conversation_id,
            "user_message_id": prepared.user_message_id,
            "assistant_message_id": prepared.assistant_message_id,
        }
    except AIProviderError as error:
        await run_in_threadpool(
            chat_service.finalize_assistant_message,
            prepared.conversation_id,
            prepared.assistant_message_id,
            content="",
            thinking_content=None,
            status=MessageStatus.ERROR,
            error_message=str(error),
        )
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
        ) from error
    except RuntimeError as error:
        err_msg = str(error) or "AI provider failed to generate a response"
        await run_in_threadpool(
            chat_service.finalize_assistant_message,
            prepared.conversation_id,
            prepared.assistant_message_id,
            content="",
            thinking_content=None,
            status=MessageStatus.ERROR,
            error_message=err_msg,
        )
        raise HTTPException(status_code=502, detail=err_msg) from error


async def stream_chat(
    db: Session, user_id: UUID, request: ChatRequest, http_request: Request
) -> StreamingResponse:
    prepared = await run_in_threadpool(
        chat_service.prepare_chat_turn, db, user_id, request
    )
    return await _stream_prepared_turn(prepared, http_request)


async def regenerate_chat(
    db: Session, user_id: UUID, request: RegenerateRequest, http_request: Request
) -> StreamingResponse:
    prepared = await run_in_threadpool(
        chat_service.prepare_regenerate_turn, db, user_id, request
    )
    return await _stream_prepared_turn(prepared, http_request)
