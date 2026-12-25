import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from time import monotonic, perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from evidoc.api.auth import router as auth_router
from evidoc.api.documents import router as document_router
from evidoc.api.embeddings import router as embedding_router
from evidoc.api.extraction import router as extraction_router
from evidoc.api.health import router
from evidoc.api.indexing import router as index_router
from evidoc.api.workspaces import router as workspace_router
from evidoc.auth.errors import AuthFailure
from evidoc.auth.service import AuthResources
from evidoc.core.config import Settings, get_settings
from evidoc.core.logging import configure_logging
from evidoc.documents.errors import DocumentFailure
from evidoc.extraction.canonical import ExtractionFailure
from evidoc.indexing.chunking import IndexFailure
from evidoc.persistence.database import create_database_engine
from evidoc.workspaces.context import WorkspaceFailure

logger = logging.getLogger("evidoc")


def create_app(settings: Settings | None = None) -> FastAPI:
    try:
        resolved = settings or get_settings()
    except ValidationError:
        raise RuntimeError("Invalid Citelith configuration; check the setup guide") from None
    configure_logging(resolved.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.database = create_database_engine(resolved)
        try:
            app.state.auth = await AuthResources.create(resolved, app.state.database)
            try:
                yield
            finally:
                await app.state.auth.close()
        finally:
            app.state.database.dispose()

    app = FastAPI(
        title="Citelith API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )

    app.state.settings = resolved

    def problem(request: Request, status: int, title: str, code: str) -> JSONResponse:
        return JSONResponse(
            status_code=status,
            media_type="application/problem+json",
            content={
                "type": f"urn:evidoc:problem:{code}",
                "title": title,
                "status": status,
                "code": code,
                "request_id": request.state.request_id,
            },
        )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = str(uuid4())
        request.state.started_at = monotonic()
        start = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.error("request_failed", extra={"request_id": request.state.request_id})
            response = problem(request, 500, "Internal server error", "internal_error")
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        logger.info(
            "request_completed",
            extra={
                "request_id": request.state.request_id,
                "method": request.method,
                "status": response.status_code,
                "duration_ms": round((perf_counter() - start) * 1000, 2),
            },
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _error: RequestValidationError) -> JSONResponse:
        return problem(request, 422, "Request validation failed", "validation_error")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        return problem(request, error.status_code, "Request could not be completed", "http_error")

    @app.exception_handler(AuthFailure)
    async def auth_error(request: Request, error: AuthFailure) -> JSONResponse:
        response = problem(request, error.status, "Authentication request rejected", "auth_failure")
        if error.status == 401 and request.url.path in {
            "/api/v1/auth/csrf",
            "/api/v1/auth/me",
            "/api/v1/auth/logout",
        }:
            policy = request.app.state.auth.policy
            response.delete_cookie(
                policy.session_cookie,
                path="/",
                secure=policy.secure,
                httponly=True,
                samesite="lax",
            )
        return response

    @app.exception_handler(WorkspaceFailure)
    async def workspace_error(request: Request, error: WorkspaceFailure) -> JSONResponse:
        return problem(
            request,
            error.status,
            "Workspace request could not be completed",
            "workspace_unavailable",
        )

    @app.exception_handler(DocumentFailure)
    async def document_error(request: Request, error: DocumentFailure) -> JSONResponse:
        return problem(request, error.status, "Document request could not be completed", error.code)

    @app.exception_handler(ExtractionFailure)
    async def extraction_error(request: Request, error: ExtractionFailure) -> JSONResponse:
        return problem(
            request,
            error.status,
            "Text extraction could not be completed",
            # The only distinct code: it describes this computer, never a document.
            error.code if error.code == "parser_unavailable" else "extraction_unavailable",
        )

    @app.exception_handler(IndexFailure)
    async def index_error(request: Request, error: IndexFailure) -> JSONResponse:
        return problem(request, error.status, "Index request could not be completed", error.code)

    app.include_router(embedding_router, prefix="/api/v1")
    app.include_router(index_router, prefix="/api/v1")
    app.include_router(extraction_router, prefix="/api/v1")
    app.include_router(document_router, prefix="/api/v1")
    app.include_router(workspace_router, prefix="/api/v1")
    app.include_router(router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    return app
