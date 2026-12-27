"""EC2-hosted FastAPI chat inference service (runs behind Tailscale Funnel).

Eliminates Vercel's 60-second serverless timeout for CPU-hosted Qwen3 4B
streaming and long code generation while sharing the exact same JWT auth and
Neon PostgreSQL database as the main Vercel backend.
"""

import asyncio
from contextlib import asynccontextmanager, suppress
import hmac
import json

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
import httpx
from starlette.concurrency import run_in_threadpool

from app.core.config import (
    ALLOWED_ORIGINS,
    APP_NAME,
    APP_VERSION,
    OLLAMA_API_KEY,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_THINK,
    OLLAMA_WARMUP_ON_STARTUP,
)
from app.core.database import verify_database_connection
from app.middleware.error_handler import register_exception_handlers
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.routes.chat_routes import router as chat_router
from app.services.ai_service import (
    close_ai_client,
    init_ai_client,
    warm_up_model,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_ai_client()
    warmup_task: asyncio.Task[None] | None = None
    if OLLAMA_WARMUP_ON_STARTUP:
        warmup_task = asyncio.create_task(warm_up_model())
    try:
        yield
    finally:
        if warmup_task is not None and not warmup_task.done():
            warmup_task.cancel()
        await close_ai_client()


app = FastAPI(
    title=f"{APP_NAME} (EC2 Inference)",
    description="Dedicated streaming chat inference service for S_Chat running on EC2 behind Tailscale Funnel.",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(RequestIDMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)

app.include_router(chat_router)


def _verify_ollama_api_key(request: Request) -> None:
    """Enforce Bearer token auth using OLLAMA_API_KEY for /api/chat proxy calls."""
    if not OLLAMA_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="OLLAMA_API_KEY is not configured on this inference server.",
        )

    auth_header = request.headers.get("authorization", "")
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Missing Bearer API key.")

    if not hmac.compare_digest(token.strip(), OLLAMA_API_KEY):
        raise HTTPException(status_code=401, detail="Invalid API key.")


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "app": APP_NAME,
        "runtime": "ec2-inference",
        "model": OLLAMA_MODEL,
        "think": OLLAMA_THINK,
    }


@app.get("/health/ready")
async def health_ready():
    ok, val = await run_in_threadpool(verify_database_connection)
    ollama_status = "unconfigured"
    if OLLAMA_BASE_URL:
        try:
            client = init_ai_client()
            res = await client.get("/api/tags", timeout=5.0)
            ollama_status = "reachable" if res.status_code == 200 else f"http_{res.status_code}"
        except Exception:
            ollama_status = "unreachable"

    if not ok:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unready",
                "database": "failed",
                "ollama": ollama_status,
            },
        )
    return {
        "status": "ready",
        "app": APP_NAME,
        "runtime": "ec2-inference",
        "model": OLLAMA_MODEL,
        "database": "connected",
        "select_1": val,
        "ollama": ollama_status,
    }


@app.post("/api/show")
async def authenticated_ollama_show(request: Request):
    """Authenticated /api/show metadata pass-through so callers can inspect model capabilities."""
    _verify_ollama_api_key(request)

    try:
        body = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON request body.") from exc

    client = init_ai_client()
    try:
        upstream = await client.post("/api/show", json=body, timeout=15.0)
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            media_type=upstream.headers.get("content-type", "application/json"),
        )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="Ollama /api/show timed out.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=503, detail="Local Ollama daemon is unreachable.") from exc


@app.post("/api/chat")
async def authenticated_ollama_chat(request: Request):
    """Authenticated pass-through to local 127.0.0.1:11434 Ollama for fallback callers."""
    _verify_ollama_api_key(request)

    try:
        body = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON request body.") from exc

    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object.")

    client = init_ai_client()
    is_streaming = bool(body.get("stream", True))

    if not is_streaming:
        try:
            upstream = await client.post("/api/chat", json=body)
            return Response(
                content=upstream.content,
                status_code=upstream.status_code,
                media_type=upstream.headers.get("content-type", "application/json"),
            )
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail="Ollama request timed out.") from exc
        except httpx.RequestError as exc:
            raise HTTPException(status_code=503, detail="Local Ollama daemon is unreachable.") from exc

    async def stream_ndjson():
        try:
            async with client.stream("POST", "/api/chat", json=body) as upstream:
                if upstream.status_code >= 400:
                    err_bytes = await upstream.aread()
                    err_msg = err_bytes.decode("utf-8", errors="replace").strip() or f"HTTP {upstream.status_code}"
                    yield (json.dumps({"error": err_msg}) + "\n").encode("utf-8")
                    return

                async for chunk in upstream.aiter_bytes():
                    if await request.is_disconnected():
                        break
                    if chunk:
                        yield chunk
        except httpx.TimeoutException:
            yield (json.dumps({"error": "Ollama stream timed out."}) + "\n").encode("utf-8")
        except httpx.RequestError:
            yield (json.dumps({"error": "Local Ollama daemon is unreachable."}) + "\n").encode("utf-8")
        except asyncio.CancelledError:
            with suppress(Exception):
                pass
            raise

    return StreamingResponse(
        stream_ndjson(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
