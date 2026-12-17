import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import (
    APP_NAME,
    APP_VERSION,
    FRONTEND_URL,
    OLLAMA_MODEL,
    OLLAMA_WARMUP_ON_STARTUP,
)
from app.core.database import verify_database_connection
from app.middleware.error_handler import register_exception_handlers
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.routes.auth_routes import router as auth_router
from app.routes.chat_routes import router as chat_router
from app.routes.conversation_routes import router as conversation_router
from app.services.ai_service import close_ai_client, init_ai_client, warm_up_model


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
    title=APP_NAME,
    description="Layered FastAPI backend for the S_Chat AI Platform.",
    version=APP_VERSION,
    lifespan=lifespan,
)

allowed_origins = list(
    dict.fromkeys(
        [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            FRONTEND_URL.rstrip("/"),
        ]
    )
)

app.add_middleware(RequestIDMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(conversation_router)


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "app": APP_NAME,
        "model": OLLAMA_MODEL,
    }


@app.get("/health/ready")
async def health_ready():
    ok, val = await run_in_threadpool(verify_database_connection)
    if not ok:
        return JSONResponse(
            status_code=503,
            content={"status": "unready", "database": "failed"},
        )
    return {
        "status": "ready",
        "app": APP_NAME,
        "model": OLLAMA_MODEL,
        "database": "connected",
        "select_1": val,
    }
