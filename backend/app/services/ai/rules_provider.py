"""Deterministic rules-engine provider wrapper (Phase 3)."""

from __future__ import annotations

import time

from app.services.ai.base import (
    BriefProvider,
    GenerationRequest,
    ProviderOutcome,
    ProviderResult,
)
from app.services.brief_generator import generate_initial_brief


class RulesEngineProvider(BriefProvider):
    @property
    def name(self) -> str:
        return "rules-engine"

    def generate(self, request: GenerationRequest) -> ProviderResult:
        t0 = time.perf_counter()
        try:
            brief = generate_initial_brief(
                source_text=request.source_text,
                title=request.title,
                brief_id=request.brief_id,
                now=request.now,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return ProviderResult(
                outcome=ProviderOutcome.SUCCESS,
                provider_name=self.name,
                model_name=None,
                brief=brief,
                duration_ms=elapsed_ms,
            )
        except ValueError:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return ProviderResult(
                outcome=ProviderOutcome.SCHEMA_VALIDATION_ERROR,
                provider_name=self.name,
                model_name=None,
                safe_error_category="invalid_source_text",
                duration_ms=elapsed_ms,
            )
        except Exception:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return ProviderResult(
                outcome=ProviderOutcome.INTERNAL_ERROR,
                provider_name=self.name,
                model_name=None,
                safe_error_category="rules_engine_error",
                duration_ms=elapsed_ms,
            )
