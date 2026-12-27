import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import (
    ALLOWED_ORIGINS,
    APP_NAME,
    APP_VERSION,
    IS_SERVERLESS,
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

app.include_router(auth_router)
app.include_router(conversation_router)

if not IS_SERVERLESS:
    # Local single-process development only; in Vercel production, AI inference
    # is served by app.ec2_chat_app:app on EC2 to avoid the 60s serverless timeout.
    app.include_router(chat_router)
else:
    @app.api_route(
        "/api/v1/chat/{rest:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    async def disabled_vercel_chat_inference(rest: str = ""):
        return JSONResponse(
            status_code=410,
            content={
                "detail": "AI chat inference is disabled on Vercel serverless functions due to the 60-second execution limit. Send chat requests directly to the EC2 inference endpoint.",
                "error": {
                    "code": "vercel_inference_disabled",
                    "message": "AI chat inference is disabled on Vercel serverless functions due to the 60-second execution limit. Send chat requests directly to the EC2 inference endpoint.",
                },
            },
        )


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
