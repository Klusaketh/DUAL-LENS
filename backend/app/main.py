"""Creates the FastAPI application."""

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException

from app import __version__
from app.api.v1 import api_router
from app.config import get_settings
from app.database.session import check_database, create_tables, get_database
from app.security import refusals
from app.security.request_limits import MAX_JSON_BYTES, BodyTimeLimit, names_too_much
from app.services import verification_engine
from app.services.evaluation_orchestrator import recover_interrupted_jobs
from app.services.redaction import clean_json
from app.utils import context, logs, request_log
from app.utils.errors import AppError

logger = logging.getLogger("dual_lens")

HTTP_ERRORS = {
    401: ("UNAUTHENTICATED", None), 403: ("FORBIDDEN", None), 404: ("NOT_FOUND", None),
    408: ("REQUEST_TIMEOUT", None), 413: ("FILE_TOO_LARGE", "The request is too large."),
}
# The API answers with data, never with pages. A browser that opens an answer directly must not run anything in it.
SAFE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}
ONLY_HTTPS = "max-age=31536000; includeSubDomains"  # browsers remember for one year to use https
DOCUMENTATION = ("/docs", "/redoc")  # loads its own scripts, only on a developer's computer


def error_response(
    request: Request, status: int, code: str, message: str, details: dict | None = None
) -> JSONResponse:
    """The one error format of the API (API_SPECIFICATION.md section 1.2)."""
    request_id = getattr(request.state, "request_id", "")
    request.state.error_code = code  # for the log line of this request
    body = clean_json({"code": code, "message": message, "details": details or {}, "request_id": request_id})
    return JSONResponse({"error": body}, status_code=status)


def _add_headers(request: Request, response: Response) -> None:
    response.headers["X-Request-ID"] = request.state.request_id
    for name, value in SAFE_HEADERS.items():
        if name == "Content-Security-Policy" and request.url.path.startswith(DOCUMENTATION):
            continue
        response.headers.setdefault(name, value)
    if get_settings().deployment_mode == "hosted":
        response.headers["Strict-Transport-Security"] = ONLY_HTTPS


def _start_database() -> None:
    settings = get_settings()
    settings.check_deployment()
    verification_engine.check_rule()
    if get_database().is_sqlite:
        create_tables()
    check_database(settings.deployment_mode)
    if settings.evaluation_concurrency < 1:
        raise RuntimeError("Evaluation concurrency must be positive.")
    if settings.job_mode == "inline":
        recover_interrupted_jobs()
    elif get_database().is_sqlite:
        raise RuntimeError("Worker mode requires PostgreSQL.")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await run_in_threadpool(_start_database)
    yield


def create_app() -> FastAPI:
    logs.configure()
    # The interactive documentation is for development, not for the public server.
    docs = {"openapi_url": None} if get_settings().deployment_mode == "hosted" else {}
    # Only the upload of a document may be larger, see api/v1/submissions.py.
    app = FastAPI(title="Dual Lens API", version=__version__, lifespan=lifespan, **docs)
    app.include_router(api_router, prefix="/api/v1", max_body_size=MAX_JSON_BYTES)
    _add_error_handlers(app)
    app.add_middleware(BodyTimeLimit)

    @app.middleware("http")
    async def add_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = str(uuid.uuid4())
        context.request_id.set(request.state.request_id)  # the audit log stores the same ID
        started = time.perf_counter()
        try:
            if names_too_much(request.headers):
                response = error_response(request, 413, "FILE_TOO_LARGE", "The request is too large.")
            else:
                response = await call_next(request)
        except Exception:
            # Details go to the server log only, never to the user.
            logger.exception("Unexpected error, request_id=%s", request.state.request_id)
            response = error_response(request, 500, "INTERNAL_ERROR", "Something went wrong on the server.")
        _add_headers(request, response)
        request_log.record(request, response.status_code, time.perf_counter() - started)
        return response

    # Added last, so that it also covers the error responses above.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",")],
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match"],
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )
    return app


def _add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
        await run_in_threadpool(refusals.record, request, error)
        return error_response(request, error.status_code, error.code, error.message, error.details)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        # Only the field and the message: never echo the input (it may be a password).
        fields = [
            {"field": ".".join(str(part) for part in item["loc"]), "message": item["msg"]}
            for item in error.errors()
        ]
        return error_response(
            request, 422, "VALIDATION_ERROR", "Please check the highlighted fields.", {"fields": fields}
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(request: Request, error: IntegrityError) -> JSONResponse:
        # PostgreSQL puts the values, such as an e-mail address, into a separate detail text. It stays out of the log.
        diagnosis = getattr(error.orig, "diag", None)
        rule = diagnosis.message_primary if diagnosis else error.orig
        logger.warning("Database rule refused a change: %s, request_id=%s", rule, request.state.request_id)
        return error_response(request, 409, "DUPLICATE", "This change conflicts with existing data.")

    @app.exception_handler(OperationalError)
    async def handle_database_outage(request: Request, error: OperationalError) -> JSONResponse:
        logger.error("Database not available: %s, request_id=%s", type(error.orig).__name__, request.state.request_id)
        return error_response(
            request, 503, "SERVICE_UNAVAILABLE", "The database does not answer at the moment. Please try again.")

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        code, message = HTTP_ERRORS.get(error.status_code, ("BAD_REQUEST", None))
        return error_response(request, error.status_code, code, message or str(error.detail))


app = create_app()
