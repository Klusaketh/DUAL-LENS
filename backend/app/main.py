"""Creates the FastAPI application."""

import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException

from app.api.v1 import api_router
from app.config import get_settings
from app.database.session import create_tables, get_database
from app.services.evaluation_orchestrator import recover_interrupted_jobs
from app.utils.errors import AppError

logger = logging.getLogger("dual_lens")

HTTP_ERROR_CODES = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 413: "FILE_TOO_LARGE"}


def error_response(
    request: Request, status: int, code: str, message: str, details: dict | None = None
) -> JSONResponse:
    """The one error format of the API (API_SPECIFICATION.md section 1.2)."""
    request_id = getattr(request.state, "request_id", "")
    body = {"code": code, "message": message, "details": details or {}, "request_id": request_id}
    return JSONResponse({"error": body}, status_code=status)


def _is_too_large(request: Request) -> bool:
    """One file of the maximum size plus 1 MB for the rest of the form."""
    length = request.headers.get("content-length", "")
    return length.isdigit() and int(length) > get_settings().max_file_bytes + 1024 * 1024


def _start_database() -> None:
    get_settings().check_deployment()
    if get_database().is_sqlite:
        create_tables()
    settings = get_settings()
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
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = FastAPI(title="Dual Lens API", version="1.0.0-prototype", lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")
    _add_error_handlers(app)

    @app.middleware("http")
    async def add_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = str(uuid.uuid4())
        try:
            if _is_too_large(request):  # refused before the body is read
                response = error_response(request, 413, "FILE_TOO_LARGE", "The request is too large.")
            else:
                response = await call_next(request)
        except Exception:
            # Details go to the server log only, never to the user.
            logger.exception("Unexpected error, request_id=%s", request.state.request_id)
            response = error_response(request, 500, "INTERNAL_ERROR", "Something went wrong on the server.")
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    # Added last, so that it also covers the error responses above.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in get_settings().cors_origins.split(",")],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "If-Match"],
        expose_headers=["Content-Disposition", "X-Request-ID"],
    )
    return app


def _add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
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
        logger.warning("Database constraint refused a change: %s", error.orig)
        return error_response(request, 409, "DUPLICATE", "This change conflicts with existing data.")

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = HTTP_ERROR_CODES.get(error.status_code, "BAD_REQUEST")
        return error_response(request, error.status_code, code, str(error.detail))


app = create_app()
