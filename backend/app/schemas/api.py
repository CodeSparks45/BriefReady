"""Additive Phase 4 API schemas for persistent briefs and generation history.

Does NOT modify the frozen v1.0.0 `BriefResponse` contract in `app/schemas/brief.py`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.brief import BriefResponse, BriefStatus


class CreateBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_text: str = Field(min_length=1, max_length=10000)
    title: Optional[str] = Field(default=None, max_length=200)

    @field_validator("source_text")
    @classmethod
    def reject_whitespace_only(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("source_text must not be empty or whitespace-only.")
        return value


class BriefSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    title: Optional[str] = None
    status: BriefStatus
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    generation_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class BriefDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    title: Optional[str] = None
    status: BriefStatus
    source_text: str
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    latest_brief: Optional[BriefResponse] = None
    generation_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class GenerationHistoryItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    brief_id: UUID
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    provider_name: str
    generation_status: str
    created_at: datetime


class GenerationDetailResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    brief_id: UUID
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    provider_name: str
    generation_status: str
    created_at: datetime
    brief_response: BriefResponse


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    database: str
    engine: str
    environment: str
