"""Generation orchestrator with deterministic rules-engine fallback (Phase 6)."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.schemas.brief import BriefResponse
from app.services.ai.base import (
    BriefProvider,
    FALLBACK_ELIGIBLE_OUTCOMES,
    GenerationProvenance,
    GenerationRequest,
    ProviderOutcome,
)
from app.services.ai.rules_provider import RulesEngineProvider

logger = logging.getLogger("briefready.generation")


@dataclass(frozen=True)
class OrchestratedGenerationResult:
    brief: BriefResponse
    provenance: GenerationProvenance


class GenerationOrchestrator:
    """Runs the configured primary provider and falls back safely to `rules-engine`."""

    def __init__(
        self,
        primary_provider: BriefProvider,
        fallback_provider: BriefProvider | None = None,
    ) -> None:
        self._primary = primary_provider
        self._fallback = fallback_provider or RulesEngineProvider()

    @property
    def active_primary_name(self) -> str:
        return self._primary.name

    def generate(self, request: GenerationRequest) -> OrchestratedGenerationResult:
        t0 = time.perf_counter()
        primary_result = self._primary.generate(request)

        if primary_result.outcome == ProviderOutcome.SUCCESS and primary_result.brief is not None:
            brief = primary_result.brief
            provenance = GenerationProvenance(
                requested_provider=self._primary.name,
                actual_provider=primary_result.provider_name,
                model_name=primary_result.model_name,
                fallback_occurred=False,
                fallback_reason=None,
                duration_ms=(time.perf_counter() - t0) * 1000.0,
                schema_validation_outcome="valid",
                evidence_verified_count=brief.verification_summary.verified_evidence_count
                + brief.verification_summary.offset_corrected_count,
                evidence_downgraded_count=brief.verification_summary.downgraded_count,
            )
            logger.info(
                "Generation succeeded requested=%s actual=%s model=%s fallback=false duration_ms=%.1f",
                provenance.requested_provider,
                provenance.actual_provider,
                provenance.model_name,
                provenance.duration_ms,
            )
            return OrchestratedGenerationResult(brief=brief, provenance=provenance)

        # If primary already IS the fallback provider or error is non-recoverable, raise
        if (
            self._primary.name == self._fallback.name
            or primary_result.outcome not in FALLBACK_ELIGIBLE_OUTCOMES
        ):
            raise RuntimeError(
                f"Generation failed with outcome={primary_result.outcome.value}"
            )

        # Deterministic fallback — never misreported as Gemini success
        fallback_result = self._fallback.generate(request)
        if fallback_result.outcome != ProviderOutcome.SUCCESS or fallback_result.brief is None:
            raise RuntimeError("Both primary provider and deterministic fallback failed.")

        brief = fallback_result.brief
        provenance = GenerationProvenance(
            requested_provider=self._primary.name,
            actual_provider=fallback_result.provider_name,
            model_name=fallback_result.model_name,
            fallback_occurred=True,
            fallback_reason=primary_result.outcome.value,
            duration_ms=(time.perf_counter() - t0) * 1000.0,
            schema_validation_outcome="valid",
            evidence_verified_count=brief.verification_summary.verified_evidence_count
            + brief.verification_summary.offset_corrected_count,
            evidence_downgraded_count=brief.verification_summary.downgraded_count,
            safe_error_category=primary_result.safe_error_category,
        )
        logger.warning(
            "Generation fallback requested=%s actual=%s reason=%s category=%s duration_ms=%.1f",
            provenance.requested_provider,
            provenance.actual_provider,
            provenance.fallback_reason,
            provenance.safe_error_category,
            provenance.duration_ms,
        )
        return OrchestratedGenerationResult(brief=brief, provenance=provenance)
