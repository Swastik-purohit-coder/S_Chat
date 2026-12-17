"""Application domain exceptions mapped to consistent HTTP responses."""

from fastapi import status


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "app_error",
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class AuthenticationError(AppException):
    """Raised when credentials or tokens are missing, invalid, or expired."""

    def __init__(
        self,
        message: str = "Authentication required",
        code: str = "authentication_failed",
    ) -> None:
        super().__init__(
            message,
            code=code,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class ConflictError(AppException):
    """Raised on uniqueness conflicts such as duplicate email registration."""

    def __init__(self, message: str = "Resource already exists") -> None:
        super().__init__(
            message,
            code="conflict",
            status_code=status.HTTP_409_CONFLICT,
        )


class NotFoundError(AppException):
    """Raised when a requested entity does not exist."""

    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(
            message,
            code="not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ForbiddenError(AppException):
    """Raised when a user accesses a resource owned by another user."""

    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(
            message,
            code="forbidden",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class RateLimitError(AppException):
    """Raised when a client exceeds configured request rate limits."""

    def __init__(self, message: str = "Too many requests. Please slow down.") -> None:
        super().__init__(
            message,
            code="rate_limit_exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
