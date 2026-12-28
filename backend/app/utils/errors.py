"""Application errors. Every one becomes the same JSON error format (API spec 1.2)."""

from typing import Any


class AppError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(
        self, message: str, details: dict[str, Any] | None = None, code: str | None = None, reason: str | None = None
    ):
        super().__init__(message)
        self.message = message
        self.details = details or {}
        # Why access was refused. Only for the audit log, never part of the answer.
        self.reason = reason
        if code:
            self.code = code


class BadRequestError(AppError):
    pass


class DeadlinePassedError(AppError):
    code = "DEADLINE_PASSED"


class FileRejectedError(AppError):
    code = "FILE_REJECTED"


class FileTooLargeError(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"


class AuthenticationError(AppError):
    status_code = 401
    code = "UNAUTHENTICATED"


class PermissionDeniedError(AppError):
    status_code = 403
    code = "FORBIDDEN"


class NotFoundError(AppError):
    """Also used when the user is not allowed to know that the object exists."""

    status_code = 404
    code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "DUPLICATE"


class InvalidStateError(AppError):
    status_code = 409
    code = "INVALID_STATE"


class AlreadyFinalizedError(AppError):
    status_code = 409
    code = "ALREADY_FINALIZED"


class RubricNotApprovedError(AppError):
    status_code = 409
    code = "RUBRIC_NOT_APPROVED"


class RequestValidationFailed(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "SERVICE_UNAVAILABLE"


class RateLimitedError(AppError):
    status_code = 429
    code = "RATE_LIMITED"
