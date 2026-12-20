# BriefReady — Phase 6: Gemini Integration & Generation Quality

Adds an optional Google Gemini structured-output provider (`google-genai>=1.0,<2.0`) behind a clean provider abstraction while keeping the Phase 2 deterministic verifier authoritative and the Phase 3 rules engine as a safe fallback.

## Provider Architecture (`backend/app/services/ai/`)

- `base.py` — Typed `BriefProvider` interface, `ProviderOutcome` enum, `GenerationProvenance`, and strict `CandidateBriefExtraction` Pydantic schemas (`extra="forbid"` — models cannot emit offsets, hashes, or `verification_status`).
- `candidate_builder.py` — Maps validated candidates through Phase 2 `verifier.py` (`verify_requirement_evidence` / `verify_evidence_item`) to construct a frozen v1.0.0 `BriefResponse`. Because exact quote matching does not establish semantic entailment, AI-derived requirements default to `NEEDS_REVIEW` (while preserving exact textual verification status on `evidence[]`). Cue ambiguity checks verifier warnings and validates `extracted_value` against `evidence_quote` (including ASCII/Devanagari numeric & currency parity for budgets). Demotes deliverables linked to non-`CONFIRMED` requirements.
- `gemini_provider.py` — Official `google-genai` SDK adapter (`gemini-3.5-flash-lite` default). Lazy SDK import, explicit `<CLIENT_REQUEST>` data delimiters for prompt-injection hygiene, `temperature=0.0`, `max_output_tokens=4096`, bounded retries, safe error classification.
- `rules_provider.py` — Wraps Phase 3 deterministic `generate_initial_brief`.
- `orchestrator.py` — Runs the primary provider, logs safe provenance metadata (never keys, raw exceptions, or full source text), and falls back deterministically to `rules-engine` on failure without misreporting fallback as Gemini success.

## Environment Variables (`backend/.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `GENERATION_PROVIDER` | `rules-engine` | `rules-engine` or `gemini` |
| `GEMINI_API_KEY` | *(empty)* | Required only when `GENERATION_PROVIDER=gemini` |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Low-cost structured-output Gemini model |
| `GEMINI_TIMEOUT_SECONDS` | `20` | Per-request timeout (passed to SDK `HttpOptions.timeout` in ms) |
| `GEMINI_MAX_RETRIES` | `1` | Bounded retry count (capped at 2; auth/config errors never retried) |

## Deterministic Rules Fixes

1. **Deadline extraction (`brief_generator.py`):** Added explicit support for `before 15 February`, `by 15 February`, `on or before 15 February`, `no later than 15 February`, and `within 10 days` without inventing years or overmatching unrelated `"before we start"`.
2. **Devanagari digit budgets (`brief_generator.py`):** Added Devanagari digit range (`०-९`, U+0966..U+096F) support to `_BUDGET_RE` plus `parse_numeric_amount()` for internal numeric parsing without modifying `source_text` or verbatim evidence quotes.

## Verification & Honest Status

- **Mocked provider, evidence-safety, fallback & rules tests:** All executed cleanly in `backend/tests/test_ai_providers.py` (no API key required).
- **Live Gemini API smoke test:** **NOT TESTED** (`GEMINI_API_KEY` is not set in this environment).
- **Provenance limitation:** The frozen v1.0.0 `BriefResponse` contract cannot store `fallback_occurred` or `fallback_reason` directly; provenance is emitted to structured backend logs and the actual `provider_name` (`gemini` vs. `rules-engine`) is stored truthfully in `brief_generations.provider_name` and `provider_metadata.provider_name`.
