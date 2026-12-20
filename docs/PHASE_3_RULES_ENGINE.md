# BriefReady — Phase 3: Deterministic Rules-Based Initial Brief Generator

Module: [`backend/app/services/brief_generator.py`](../backend/app/services/brief_generator.py)
Tests: [`backend/tests/test_brief_generator.py`](../backend/tests/test_brief_generator.py)
Contract: Frozen v1.0.0 (`docs/brief-response.schema.json`, `backend/app/schemas/brief.py`)

---

## 1. Why Deterministic Rules Come Before LLM Integration

1. **Verifiable Baseline:** Proves the end-to-end pipeline (segmentation → extraction → Phase 2 verification → contract validation) works reliably with **zero** network, quota, or API-key dependency.
2. **Comparison Benchmark:** Gives Phase 10 a reproducible, zero-variance deterministic baseline alongside LLM-assisted extraction.
3. **Resilience:** Keeps BriefReady honest and usable even if an external LLM provider is unavailable or rate-limited.

---

## 2. Architecture & Pipeline

```text
raw source_text (immutable, 1..10,000 chars)
  ├─► compute_source_sha256(source_text)        # UTF-8 lowercase hex
  ├─► segment_source_text(source_text)          # exact [start, end) code-point spans
  ├─► _extract_cues(source_text)                # budget & deadline cues + verifier
  ├─► _classify_requirements(...)               # conservative rules + verifier gate
  ├─► _detect_missing_info(source_text, cues)   # general scoping gaps (no quotes)
  ├─► _build_deliverables(requirements)         # grounded only in extracted items
  ├─► _build_questions(...)                     # transparent P1 / P2 / P3 rules
  └─► BriefResponse.model_validate(...)         # frozen v1.0.0 contract enforcement
```

No external dependencies beyond Python stdlib, `app.schemas.brief`, and `app.services.verifier`.

---

## 3. Extraction & Classification Rules

| Rule | Resulting Category | Behavior |
|---|---|---|
| Cross-sentence shared topic keyword with opposite polarity | `NEEDS_REVIEW` | Flags potential contradiction without choosing a winner. |
| Negation / exclusion (`no`, `not`, `without`, `don't`, `nahi`, `mat`, `नहीं`, `मत`) | `NEEDS_REVIEW` | Prevents turning an exclusion into an active requirement. |
| Conditional / uncertain (`if`, `maybe`, `might`, `later`, `optional`, `?`) | `UNCLEAR` | Never promotes conditional wishes into unconditional scope. |
| Subjective style cues (`modern`, `simple`, `clean`, `fast`, `mobile-friendly`) | `UNCLEAR` | Prompts for concrete references or measurable criteria. |
| Vague deadline cue (`ASAP`, `urgent`, `soon`, `next month`) | `UNCLEAR` / ambiguous cue | Never fabricates a calendar date. |
| Approximate / currency-less / conditional budget (`around 30k`, `up to 40k if...`) | Ambiguous `CueItem` | Preserves exact phrasing; never invents currency or fixed cap. |
| Explicit intent statement without negation, condition, or vagueness | Proposed `CONFIRMED` | Verified through Phase 2 `verify_requirement_evidence`; downgraded to `NEEDS_REVIEW` on any verifier warning or failure. |
| Unmatched statement | `UNCLEAR` | Preserved for clarification rather than silently dropped or assumed confirmed. |

### Missing Information Checks
Emits `missing_info[]` items (no source quotes) when absent:
- Budget
- Timeline & Deadline
- Hosting & Deployment
- Revisions Policy
- Acceptance Criteria
- Content & Asset Deadlines (also triggered when client says assets will arrive later)
- Authentication & User Roles (when operational/account/order flows are implied without login/role rules)

### Deliverables & Questions
- **Deliverables** are created strictly from grounded requirements referencing concrete artifacts (`website`, `app`, `page`, `menu`, `booking`, `store`, etc.) and linked via `related_req_codes`. Nothing unrequested is fabricated.
- **Clarification Questions** follow transparent Round 2 tiers:
  - `P1`: Ambiguous budget/deadline, `NEEDS_REVIEW` items, missing budget/deadline/auth.
  - `P2`: Non-style `UNCLEAR` items, missing hosting/revisions/acceptance/content deadlines.
  - `P3`: Subjective design descriptors.

---

## 4. Known Limitations (Honest Assessment)

- **Not semantic understanding:** Relies on keyword and punctuation patterns; paraphrased requirements, implicit cross-sentence references (e.g., *"make it faster"*), and nuanced business logic can be misclassified as `UNCLEAR` rather than `CONFIRMED`.
- **Sentence-boundary context clipping:** `verifier.py` clips its ±48-code-point warning window at `.`, `!`, `?`, `।`, `\r`, and `\n` so preceding-sentence negations do not contaminate unrelated affirmative sentences while preserving same-sentence negation and trailing `?` uncertainty cues.
- **Conservative exact-text deduplication:** Identical repeated sentences (ignoring case, whitespace runs, and trailing sentence punctuation) are merged into one logical requirement and one deliverable while preserving **all** distinct verbatim evidence spans and `related_req_codes` links. Distinct phrasings are never fuzzy-merged.
- **Contradiction heuristic is lexical:** `_find_contradiction_indices` checks shared 4+ character non-stopword tokens with opposite polarity; it can miss synonym conflicts or over-flag unrelated sentences sharing a generic noun.
- **Single-language focus:** English plus basic Hinglish/Devanagari cues (`chahiye`, `nahi`, `mat`, `₹`, `।`). Not a full multilingual NLP parser.
- **No scope-change versioning yet:** Follow-up comparison, revision history, dependency impact propagation, and approval workflows belong to Phases 8–9.

---

## 5. Example Run (Canonical Round 1 Bakery Input)

Input:
```text
Need a modern website for my bakery. Keep it simple. It should have a menu and an order page. Budget around 30k. Need it ASAP. I will send the logo later.
```

Deterministic output highlights (verified by `test_brief_generator.py`):
- `provider_metadata`: `provider_name="rules-engine"`, `model_name=null`, `schema_version="1.0.0"`.
- `budget_cues`: `BUD-001` (`"Budget around 30k"`, `is_ambiguous=true` — missing currency, approximate).
- `deadline_cues`: `DUE-001` (`"ASAP"`, `is_ambiguous=true` — no specific date).
- `"modern website..."`, `"Keep it simple."`, `"I will send the logo later."`: **not** marked `CONFIRMED`.
- `missing_info`: detects Hosting & Deployment, Revisions Policy, Acceptance Criteria, Content & Asset Deadlines, and Authentication & User Roles.
- `questions`: spans `P1`, `P2`, and `P3`.
- Zero unrequested payment/Stripe/card requirements invented.

---

## 6. Test Coverage

`backend/tests/test_brief_generator.py` verifies:
- Frozen Pydantic & JSON Schema conformance.
- Exact `source_text` preservation and authoritative UTF-8 SHA-256.
- Exact zero-based end-exclusive code-point offsets across every verified evidence record.
- Determinism across repeated runs.
- Domain generalization across 4 unrelated project requests (clinic, student app, portfolio, e-commerce).
- Negation, conditional budgets, contradictions, missing budget/deadline, and duplicate verbatim phrases.
- Empty, whitespace-only, oversized (>10,000 chars), very short, emoji, CRLF, and Marathi/Hindi/INR inputs.
