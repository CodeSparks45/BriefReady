"""REST endpoints for persistent briefs and generation history (Phase 4)."""

from __future__ import annotations

import logging
from collections.abc import Generator
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.db.repository import BriefRepository
from app.schemas.api import (
    BriefDetailResponse,
    BriefSummaryResponse,
    CreateBriefRequest,
    GenerationDetailResponse,
    GenerationHistoryItemResponse,
)
from app.schemas.brief import ApiErrorDetail, ApiErrorResponse, BriefResponse, BriefStatus
from app.services.ai.base import GenerationRequest

logger = logging.getLogger("briefready.api")

router = APIRouter(prefix="/briefs", tags=["briefs"])


def get_db(request: Request) -> Generator[Session, None, None]:
    yield from request.app.state.get_db()


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: str | None = None,
) -> JSONResponse:
    payload = ApiErrorResponse(
        error=ApiErrorDetail(code=code, message=message, details=details)
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


@router.post(
    "",
    response_model=BriefDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_brief(
    payload: CreateBriefRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> BriefDetailResponse | JSONResponse:
    max_chars = request.app.state.settings.max_source_chars
    if len(payload.source_text) > max_chars:
        return _error_response(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code="SOURCE_TOO_LARGE",
            message=f"source_text exceeds maximum allowed length of {max_chars} characters.",
        )

    repo = BriefRepository(db)
    brief = repo.create_brief(source_text=payload.source_text, title=payload.title)
    logger.info("Created brief id=%s sha256=%s", brief.id, brief.source_sha256[:12])

    return BriefDetailResponse(
        id=UUID(brief.id),
        title=brief.title,
        status=BriefStatus(brief.status),
        source_text=brief.source_text,
        source_sha256=brief.source_sha256,
        latest_brief=None,
        generation_count=0,
        created_at=brief.created_at,
        updated_at=brief.updated_at,
    )


@router.get("", response_model=list[BriefSummaryResponse])
def list_briefs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[BriefSummaryResponse]:
    repo = BriefRepository(db)
    rows = repo.list_briefs(limit=limit, offset=offset)
    return [
        BriefSummaryResponse(
            id=UUID(brief.id),
            title=brief.title,
            status=BriefStatus(brief.status),
            source_sha256=brief.source_sha256,
            generation_count=gen_count,
            created_at=brief.created_at,
            updated_at=brief.updated_at,
        )
        for brief, gen_count in rows
    ]


@router.get("/{brief_id}", response_model=BriefDetailResponse)
def get_brief(
    brief_id: UUID,
    db: Session = Depends(get_db),
) -> BriefDetailResponse | JSONResponse:
    repo = BriefRepository(db)
    brief = repo.get_brief(brief_id)
    if brief is None:
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="BRIEF_NOT_FOUND",
            message="Requested brief does not exist.",
        )

    latest = (
        BriefResponse.model_validate(brief.latest_response_json)
        if brief.latest_response_json is not None
        else None
    )
    return BriefDetailResponse(
        id=UUID(brief.id),
        title=brief.title,
        status=BriefStatus(brief.status),
        source_text=brief.source_text,
        source_sha256=brief.source_sha256,
        latest_brief=latest,
        generation_count=repo.count_generations(brief.id),
        created_at=brief.created_at,
        updated_at=brief.updated_at,
    )


@router.post("/{brief_id}/generate", response_model=BriefResponse)
def generate_brief(
    brief_id: UUID,
    request: Request,
    db: Session = Depends(get_db),
) -> BriefResponse | JSONResponse:
    repo = BriefRepository(db)
    brief = repo.get_brief(brief_id)
    if brief is None:
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="BRIEF_NOT_FOUND",
            message="Requested brief does not exist.",
        )

    # Always derive from immutable stored source_text (never trust client-sent text/hash)
    orchestrated = request.app.state.orchestrator.generate(
        GenerationRequest(
            source_text=brief.source_text,
            title=brief.title,
            brief_id=UUID(brief.id),
        )
    )
    generated = orchestrated.brief
    prov = orchestrated.provenance

    gen_record = repo.record_generation(brief=brief, generated=generated)
    logger.info(
        "Generated brief id=%s generation_id=%s requested=%s actual=%s fallback=%s reason=%s",
        brief.id,
        gen_record.id,
        prov.requested_provider,
        prov.actual_provider,
        prov.fallback_occurred,
        prov.fallback_reason,
    )
    return generated


@router.get("/{brief_id}/history", response_model=list[GenerationHistoryItemResponse])
def list_brief_history(
    brief_id: UUID,
    db: Session = Depends(get_db),
) -> list[GenerationHistoryItemResponse] | JSONResponse:
    repo = BriefRepository(db)
    if repo.get_brief(brief_id) is None:
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="BRIEF_NOT_FOUND",
            message="Requested brief does not exist.",
        )

    records = repo.list_history(brief_id)
    return [
        GenerationHistoryItemResponse(
            id=UUID(rec.id),
            brief_id=UUID(rec.brief_id),
            source_sha256=rec.source_sha256,
            provider_name=rec.provider_name,
            generation_status=rec.generation_status,
            created_at=rec.created_at,
        )
        for rec in records
    ]


@router.get(
    "/{brief_id}/history/{generation_id}",
    response_model=GenerationDetailResponse,
)
def get_brief_generation(
    brief_id: UUID,
    generation_id: UUID,
    db: Session = Depends(get_db),
) -> GenerationDetailResponse | JSONResponse:
    repo = BriefRepository(db)
    if repo.get_brief(brief_id) is None:
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="BRIEF_NOT_FOUND",
            message="Requested brief does not exist.",
        )

    rec = repo.get_generation(brief_id, generation_id)
    if rec is None:
        return _error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code="GENERATION_NOT_FOUND",
            message="Requested generation record does not exist for this brief.",
        )

    return GenerationDetailResponse(
        id=UUID(rec.id),
        brief_id=UUID(rec.brief_id),
        source_sha256=rec.source_sha256,
        provider_name=rec.provider_name,
        generation_status=rec.generation_status,
        created_at=rec.created_at,
        brief_response=BriefResponse.model_validate(rec.response_snapshot_json),
    )
