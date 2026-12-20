"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.api import HealthResponse

router = APIRouter(tags=["health"])


def get_db_session(request: Request):
    yield from request.app.state.get_db()


@router.get("/health", response_model=HealthResponse)
def health_check(
    request: Request,
    db: Session = Depends(get_db_session),
) -> HealthResponse:
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        engine=request.app.state.orchestrator.active_primary_name,
        environment=request.app.state.settings.environment,
    )
