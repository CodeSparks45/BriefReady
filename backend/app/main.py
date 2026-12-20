"""FastAPI application factory for BriefReady backend (Phase 4)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import briefs, health
from app.config import Settings, get_settings
from app.db.base import create_db_engine, create_session_factory, session_generator
from app.schemas.brief import ApiErrorDetail, ApiErrorResponse
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.orchestrator import GenerationOrchestrator
from app.services.ai.rules_provider import RulesEngineProvider

logger = logging.getLogger("briefready")


def _api_error(
    status_code: int,
    code: str,
    message: str,
    details: str | None = None,
) -> JSONResponse:
    payload = ApiErrorResponse(
        error=ApiErrorDetail(code=code, message=message, details=details)
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def _build_orchestrator(cfg: Settings) -> GenerationOrchestrator:
    rules_provider = RulesEngineProvider()
    if cfg.generation_provider == "gemini":
        primary = GeminiProvider(
            api_key=cfg.gemini_api_key,
            model_name=cfg.gemini_model,
            timeout_seconds=cfg.gemini_timeout_seconds,
            max_retries=cfg.gemini_max_retries,
        )
        return GenerationOrchestrator(primary_provider=primary, fallback_provider=rules_provider)
    return GenerationOrchestrator(primary_provider=rules_provider, fallback_provider=rules_provider)


def create_app(
    settings: Settings | None = None,
    orchestrator: GenerationOrchestrator | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    engine = create_db_engine(cfg.database_url)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="BriefReady API",
        version="1.0.0",
        description="Deterministic evidence-backed project brief API (Phase 4).",
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.get_db = lambda: session_generator(session_factory)
    app.state.orchestrator = orchestrator or _build_orchestrator(cfg)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return _api_error(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Request payload or parameters failed validation.",
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error_handler(
        _request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.error("Database error type=%s", type(exc).__name__)
        return _api_error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="DATABASE_ERROR",
            message="A database error occurred while processing the request.",
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        return _api_error(
            status_code=exc.status_code,
            code="HTTP_ERROR",
            message=str(exc.detail) if exc.detail else "Request failed.",
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error("Unhandled error type=%s", type(exc).__name__)
        return _api_error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="An unexpected server error occurred.",
        )

    app.include_router(health.router, prefix="/api")
    app.include_router(briefs.router, prefix="/api")

    return app


app = create_app()
