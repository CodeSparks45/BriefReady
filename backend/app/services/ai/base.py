"""Typed internal contracts for BriefReady generation providers (Phase 6).

No SDK-specific objects leak outside provider implementations.
The frozen v1.0.0 API contract in `app/schemas/brief.py` remains untouched.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.brief import (
    BriefResponse,
    CueType,
    DeliverableStatus,
    PriorityTier,
    RequirementCategory,
)


class ProviderOutcome(str, Enum):
    SUCCESS = "success"
    TIMEOUT = "timeout"
    UNAVAILABLE = "unavailable"
    RATE_LIMITED = "rate_limited"
    AUTH_ERROR = "auth_error"
    CONFIG_ERROR = "config_error"
    MALFORMED_RESPONSE = "malformed_response"
    SCHEMA_VALIDATION_ERROR = "schema_validation_error"
    INTERNAL_ERROR = "internal_error"


# Outcomes that should deterministically fall back to the Phase 3 rules engine.
FALLBACK_ELIGIBLE_OUTCOMES = frozenset(
    {
        ProviderOutcome.TIMEOUT,
        ProviderOutcome.UNAVAILABLE,
        ProviderOutcome.RATE_LIMITED,
        ProviderOutcome.AUTH_ERROR,
        ProviderOutcome.CONFIG_ERROR,
        ProviderOutcome.MALFORMED_RESPONSE,
        ProviderOutcome.SCHEMA_VALIDATION_ERROR,
        ProviderOutcome.INTERNAL_ERROR,
    }
)


# ---------------------------------------------------------------------------
# Strict candidate schemas accepted from AI providers.
# Models CANNOT supply verification_status, offsets, hashes, or metadata.
# ---------------------------------------------------------------------------


class CandidateOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name: Optional[str] = Field(default=None, max_length=200)
    purpose: str = Field(min_length=1, max_length=1000)
    intended_users: list[str] = Field(default_factory=list, max_length=20)
    summary: str = Field(min_length=1, max_length=2000)


class CandidateRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=1000)
    proposed_category: RequirementCategory
    unclear_reason: Optional[str] = Field(default=None, max_length=600)
    clarification_needed: Optional[str] = Field(default=None, max_length=600)
    evidence_quotes: list[str] = Field(default_factory=list, max_length=10)


class CandidateMissingInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=600)
    why_it_matters: str = Field(min_length=1, max_length=600)
    consequence: str = Field(min_length=1, max_length=600)


class CandidateCue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cue_type: CueType
    extracted_value: str = Field(min_length=1, max_length=200)
    is_ambiguous: bool
    note: Optional[str] = Field(default=None, max_length=500)
    evidence_quote: str = Field(min_length=1, max_length=500)


class CandidateDeliverable(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=300)
    status: DeliverableStatus
    note: Optional[str] = Field(default=None, max_length=500)
    related_requirement_indices: list[int] = Field(default_factory=list, max_length=10)


class CandidateQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    related_requirement_index: Optional[int] = Field(default=None, ge=0)
    priority_tier: PriorityTier
    priority_category: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=1, max_length=600)
    reason: str = Field(min_length=1, max_length=600)
    expected_impact: str = Field(min_length=1, max_length=600)


class CandidateBriefExtraction(BaseModel):
    """Strict structured output expected from an AI extraction provider."""

    model_config = ConfigDict(extra="forbid")

    overview: CandidateOverview
    requirements: list[CandidateRequirement] = Field(default_factory=list, max_length=60)
    missing_info: list[CandidateMissingInfo] = Field(default_factory=list, max_length=30)
    cues: list[CandidateCue] = Field(default_factory=list, max_length=20)
    deliverables: list[CandidateDeliverable] = Field(default_factory=list, max_length=40)
    questions: list[CandidateQuestion] = Field(default_factory=list, max_length=40)


@dataclass(frozen=True)
class GenerationRequest:
    source_text: str
    title: Optional[str] = None
    brief_id: Optional[UUID] = None
    now: Optional[datetime] = None


@dataclass(frozen=True)
class GenerationProvenance:
    """Safe internal provenance record (no API keys, no raw exceptions, no source text)."""

    requested_provider: str
    actual_provider: str
    model_name: Optional[str]
    fallback_occurred: bool
    fallback_reason: Optional[str]
    duration_ms: float
    schema_validation_outcome: str
    evidence_verified_count: int
    evidence_downgraded_count: int
    safe_error_category: Optional[str] = None


@dataclass(frozen=True)
class ProviderResult:
    outcome: ProviderOutcome
    provider_name: str
    model_name: Optional[str] = None
    brief: Optional[BriefResponse] = None
    safe_error_category: Optional[str] = None
    duration_ms: float = 0.0
    extra_notes: dict[str, str] = field(default_factory=dict)


class BriefProvider(ABC):
    """Abstract interface implemented by rules-engine and AI providers."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable identifier written to `provider_metadata.provider_name`."""

    @abstractmethod
    def generate(self, request: GenerationRequest) -> ProviderResult:
        """Generate a verified `BriefResponse` or return a typed failure outcome."""
