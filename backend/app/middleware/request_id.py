"""Request correlation ID pure ASGI middleware (zero streaming buffering)."""

import contextvars
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)


class RequestIDMiddleware:
    """Attach X-Request-ID to every HTTP request/response without buffering streams."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        req_id = ""
        for key, value in scope.get("headers") or ():
            if key.lower() == b"x-request-id":
                req_id = value.decode("latin-1").strip()
                break
        if not req_id:
            req_id = str(uuid.uuid4())

        scope.setdefault("state", {})["request_id"] = req_id
        token = request_id_ctx.set(req_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = req_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_id_ctx.reset(token)
