"""Global exception handlers for uniform, secret-safe JSON errors."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import AppException
from app.middleware.request_id import request_id_ctx

logger = logging.getLogger(__name__)


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
) -> JSONResponse:
    # Include both 'detail' (FastAPI/frontend compatibility) and structured 'error'.
    return JSONResponse(
        status_code=status_code,
        content={
            "detail": message,
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            },
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain, database, and fallback exception handlers."""

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        return _error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request_id=req_id,
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_exception(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.exception("Database error on req=%s: %s", req_id, type(exc).__name__)
        return _error_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="database_error",
            message="Database operation failed. Please try again.",
            request_id=req_id,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        req_id = getattr(request.state, "request_id", request_id_ctx.get("-"))
        logger.exception("Unhandled error on req=%s: %s", req_id, type(exc).__name__)
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_server_error",
            message="An unexpected internal server error occurred.",
            request_id=req_id,
        )
