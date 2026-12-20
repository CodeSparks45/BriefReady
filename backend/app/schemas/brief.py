"""Frozen Round 2 BriefReady API Contract — Pydantic schemas.

Mirrors:
  - docs/brief-response.schema.json
  - frontend/src/lib/types.ts

Offset convention:
  Zero-based, end-exclusive character indices into immutable `source_text`.
  Invariant for verified spans:
    source_text[start_offset:end_offset] == quote
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


SCHEMA_VERSION = "1.0.0"


class BriefStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"


class RequirementCategory(str, Enum):
    """Categories stored in `requirements`.

    `MISSING` is intentionally modeled in `missing_info` because absent
    information must never carry fabricated source evidence.
    """

    CONFIRMED = "CONFIRMED"
    UNCLEAR = "UNCLEAR"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    OFFSET_CORRECTED = "OFFSET_CORRECTED"
    UNVERIFIED_QUOTE = "UNVERIFIED_QUOTE"
    INVALID_OFFSETS = "INVALID_OFFSETS"
    AMBIGUOUS_MATCH = "AMBIGUOUS_MATCH"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"


class DeliverableStatus(str, Enum):
    CONFIRMED = "confirmed"
    PENDING = "pending"
    REQUIRES_APPROVAL = "requires_approval"


class PriorityTier(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class CueType(str, Enum):
    DEADLINE = "deadline"
    BUDGET = "budget"


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quote: str
    start_offset: Optional[int] = Field(default=None, ge=0)
    end_offset: Optional[int] = Field(default=None, ge=0)
    verification_status: VerificationStatus
    verification_note: Optional[str] = None

    @model_validator(mode="after")
    def validate_offset_pair(self) -> "EvidenceRecord":
        has_start = self.start_offset is not None
        has_end = self.end_offset is not None
        if has_start != has_end:
            raise ValueError("start_offset and end_offset must both be set or both be null.")
        if has_start and has_end and self.end_offset <= self.start_offset:
            raise ValueError("end_offset must be greater than start_offset.")
        return self


class ProjectOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name: Optional[str] = None
    purpose: str
    intended_users: list[str]
    summary: str


class RequirementItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    req_code: str = Field(min_length=1)
    category: RequirementCategory
    description: str = Field(min_length=1)
    unclear_reason: Optional[str] = None
    clarification_needed: Optional[str] = None
    evidence: list[EvidenceRecord]
    human_edited: bool = False
    sort_order: int = Field(ge=0)

    @model_validator(mode="after")
    def enforce_confirmed_has_verified_evidence(self) -> "RequirementItem":
        if self.category == RequirementCategory.CONFIRMED:
            verified_statuses = {
                VerificationStatus.VERIFIED,
                VerificationStatus.OFFSET_CORRECTED,
            }
            has_verified = any(
                ev.verification_status in verified_statuses
                and ev.start_offset is not None
                and ev.end_offset is not None
                for ev in self.evidence
            )
            if not has_verified:
                raise ValueError(
                    "CONFIRMED requirements must include at least one VERIFIED or "
                    "OFFSET_CORRECTED evidence record with valid offsets."
                )
        return self


class MissingInfoItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    description: str = Field(min_length=1)
    why_it_matters: str = Field(min_length=1)
    consequence: str = Field(min_length=1)
    human_edited: bool = False


class CueItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    cue_type: CueType
    extracted_value: str = Field(min_length=1)
    is_ambiguous: bool
    note: Optional[str] = None
    evidence: list[EvidenceRecord]


class ProjectCues(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deadline_cues: list[CueItem]
    budget_cues: list[CueItem]


class DeliverableItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    status: DeliverableStatus
    note: Optional[str] = None
    related_req_codes: list[str]
    human_edited: bool = False


class ClarificationQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    related_id: Optional[str] = None
    priority_tier: PriorityTier
    priority_category: str = Field(min_length=1)
    question: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    expected_impact: str = Field(min_length=1)
    human_edited: bool = False


class VerificationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_requirements: int = Field(ge=0)
    confirmed_count: int = Field(ge=0)
    unclear_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    needs_review_count: int = Field(ge=0)
    verified_evidence_count: int = Field(ge=0)
    offset_corrected_count: int = Field(ge=0)
    downgraded_count: int = Field(ge=0)
    ambiguous_match_count: int = Field(ge=0)
    unverified_quote_count: int = Field(ge=0)


class ProviderMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_name: str = Field(min_length=1)
    model_name: Optional[str] = None
    schema_version: str = Field(default=SCHEMA_VERSION, min_length=1)


class BriefResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    title: Optional[str] = None
    status: BriefStatus
    source_text: str = Field(min_length=1)
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    overview: ProjectOverview
    requirements: list[RequirementItem]
    missing_info: list[MissingInfoItem]
    cues: ProjectCues
    deliverables: list[DeliverableItem]
    questions: list[ClarificationQuestion]
    verification_summary: VerificationSummary
    provider_metadata: ProviderMetadata
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime] = None


class GenerateBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_text: str = Field(min_length=1, max_length=10000)
    title: Optional[str] = Field(default=None, max_length=200)


class UpdateBriefRequest(BaseModel):
    """Editable brief fields. `source_text` and `source_sha256` are intentionally excluded."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=200)
    overview: Optional[ProjectOverview] = None
    requirements: Optional[list[RequirementItem]] = None
    missing_info: Optional[list[MissingInfoItem]] = None
    cues: Optional[ProjectCues] = None
    deliverables: Optional[list[DeliverableItem]] = None
    questions: Optional[list[ClarificationQuestion]] = None


class ApiErrorDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: Optional[str] = None


class ApiErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: ApiErrorDetail
