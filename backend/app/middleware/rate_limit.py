"""In-memory sliding-window rate limiting middleware for auth and chat endpoints.

Note on Serverless (Vercel):
    Rate-limit buckets are stored in process memory per function instance.
    They protect individual warm instances from burst traffic, but are not
    globally shared across concurrent serverless workers or cold starts.
"""

from collections import defaultdict, deque
import threading
import time

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import (
    IS_VERCEL,
    RATE_LIMIT_AUTH_PER_MINUTE,
    RATE_LIMIT_CHAT_PER_MINUTE,
)
from app.middleware.request_id import request_id_ctx


def _extract_client_ip(request: Request) -> str:
    """Resolve the caller IP safely without trusting arbitrary client headers."""
    if IS_VERCEL:
        # Vercel overwrites x-vercel-forwarded-for at its trusted edge proxy.
        vercel_fwd = request.headers.get("x-vercel-forwarded-for", "").strip()
        if vercel_fwd:
            return vercel_fwd.split(",")[0].strip()

        real_ip = request.headers.get("x-real-ip", "").strip()
        if real_ip:
            return real_ip

        forwarded_for = request.headers.get("x-forwarded-for", "").strip()
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()

    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply per-IP sliding-window limits to sensitive auth and chat endpoints."""

    def __init__(self, app, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _limit_for_path(self, path: str, method: str) -> tuple[str, int] | None:
        if method == "OPTIONS":
            return None
        if path.startswith("/api/v1/auth/"):
            return ("auth", RATE_LIMIT_AUTH_PER_MINUTE)
        if path.startswith("/api/v1/chat/"):
            return ("chat", RATE_LIMIT_CHAT_PER_MINUTE)
        return None

    async def dispatch(self, request: Request, call_next) -> Response:
        rule = self._limit_for_path(request.url.path, request.method)
        if rule is None or rule[1] <= 0:
            return await call_next(request)

        bucket_name, max_requests = rule
        client_host = _extract_client_ip(request)
        key = f"{bucket_name}:{client_host}"
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={
                        "detail": "Too many requests. Please slow down.",
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "Too many requests. Please slow down.",
                            "request_id": req_id,
                        },
                    },
                )
            q.append(now)

        return await call_next(request)
