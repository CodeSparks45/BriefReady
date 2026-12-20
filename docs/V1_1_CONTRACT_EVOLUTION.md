# BriefReady — v1.1 Contract Evolution Design Freeze (Phase 4.5)

> **Status:** DESIGN-ONLY — Not implemented.
> **Base branch:** `feat/phase-4-backend-persistence` (`0b9676a542f7c9c885c4b1dc75733828b66a6909`)
> **Main branch:** `main` (`c307e21d932b4f26965bf6fd1064a0d986eca901`) — Phase 4 remains unmerged.
> **Scope rule:** Everything marked **PROPOSED** below is future design only. It does **not** exist in current code, database models, migrations, API routes, or TypeScript/Pydantic contracts.

---

## A. Current v1.0 Contract Audit (Verified Implementation Facts)

The frozen v1.0.0 contract is defined identically across:
- `docs/brief-response.schema.json` (JSON Schema Draft 2020-12, 16 top-level properties, 14 `$defs`)
- `backend/app/schemas/brief.py` (`SCHEMA_VERSION = "1.0.0"`, `extra="forbid"` on all models)
- `frontend/src/lib/types.ts` (strict TypeScript interfaces mirroring Pydantic)
- `docs/API_CONTRACT.md`

### Implemented Top-Level `BriefResponse` Fields (v1.0.0)
| Field | Type | Semantics |
|---|---|---|
| `id` | UUID string | Brief identifier |
| `title` | `string \| null` | Optional project title |
| `status` | `"draft" \| "approved"` | Brief status |
| `source_text` | `string` (min length 1) | Single immutable original client request |
| `source_sha256` | `string` (`^[a-f0-9]{64}$`) | Authoritative lowercase hex SHA-256 of exact UTF-8 `source_text` |
| `overview` | `ProjectOverview` | `project_name`, `purpose`, `intended_users[]`, `summary` |
| `requirements` | `RequirementItem[]` | Classified as `CONFIRMED`, `UNCLEAR`, or `NEEDS_REVIEW` |
| `missing_info` | `MissingInfoItem[]` | Represents the `MISSING` status category (no fabricated quotes) |
| `cues` | `ProjectCues` | `deadline_cues[]`, `budget_cues[]` (`CueItem`) |
| `deliverables` | `DeliverableItem[]` | Includes `related_req_codes: string[]` dependency links |
| `questions` | `ClarificationQuestion[]` | Tiered `P1`, `P2`, `P3` |
| `verification_summary` | `VerificationSummary` | Counts of requirements, gaps, and verification outcomes |
| `provider_metadata` | `ProviderMetadata` | `provider_name`, `model_name`, `schema_version` (`"1.0.0"`) |
| `created_at`, `updated_at` | ISO-8601 datetime | Timestamps |
| `approved_at` | ISO-8601 datetime \| `null` | Approval timestamp |

### Implemented Evidence & Verification Rules
- **`EvidenceRecord`:** `{ quote, start_offset, end_offset, verification_status, verification_note }` (all nullable where noted).
- **Offset convention:** Zero-based, end-exclusive **Unicode code-point** indices into `source_text` (Python `str` indexing), documented in `docs/UNICODE_OFFSETS.md`. JavaScript uses UTF-16 code units, so Phase 5 must convert offsets when highlighting non-BMP characters (e.g., emoji).
- **Verification statuses:** `VERIFIED`, `OFFSET_CORRECTED`, `UNVERIFIED_QUOTE`, `INVALID_OFFSETS`, `AMBIGUOUS_MATCH`, `HUMAN_REVIEWED`.
- **`CONFIRMED` invariant:** Enforced in both JSON Schema (`if/then`) and Pydantic (`model_validator`) — a `CONFIRMED` requirement must contain at least one `VERIFIED` or `OFFSET_CORRECTED` evidence record with non-null offsets.
- **Verifier (`backend/app/services/verifier.py`):** Pure Python, sentence-boundary-aware context clipping (`.`, `!`, `?`, `।`, `\r`, `\n`), no silent NFC/NFD or CRLF normalization, no fuzzy matching, fails closed on `NEGATION_CUE`, `UNCERTAINTY_CUE`, `VERY_SHORT_QUOTE`, `MID_WORD_MATCH`, and `HUMAN_REVIEWED`.
- **Minor pre-existing v1.0 schema nuance:** Pydantic `EvidenceRecord` enforces offset pairing (both null or both non-null) and `end_offset > start_offset`, while JSON Schema checks `minimum: 0` on each offset independently.

### Implemented Phase 4 Endpoints & Persistence
- Tables: `briefs` (`id`, `title`, `status`, `source_text`, `source_sha256`, `latest_response_json`, `created_at`, `updated_at`) and `brief_generations` (`id`, `brief_id` FK `ON DELETE CASCADE`, `source_sha256`, `provider_name`, `generation_status`, `response_snapshot_json`, `created_at`).
- Routes (implemented in `backend/app/api/routes/{health,briefs}.py`):
  - `GET /api/health`
  - `POST /api/briefs`
  - `GET /api/briefs`
  - `GET /api/briefs/{brief_id}`
  - `POST /api/briefs/{brief_id}/generate`
  - `GET /api/briefs/{brief_id}/history`
  - `GET /api/briefs/{brief_id}/history/{generation_id}`
- Note: `PATCH /api/briefs/{id}`, `POST /api/briefs/{id}/approve`, and `GET /api/briefs/{id}/export` from `docs/API_CONTRACT.md` are **not yet implemented** in Phase 4 backend (Phase 1 has client-side export only).

---

## B. Proposed v1.1 Multi-Source Model (PROPOSED — Not Implemented)

To support follow-up client messages without breaking v1.0 single-source briefs, v1.1 introduces an additive `sources[]` array on the brief response.

```json
{
  "source_id": "msg-2",
  "sequence_no": 2,
  "source_type": "client_followup",
  "text": "Customers should be able to pay online.",
  "sha256": "<lowercase-64-char-hex-sha256-of-exact-utf8-bytes>",
  "captured_at": "2026-12-20T12:30:00Z",
  "metadata": null
}
```

### Proposed `SourceRecord` Rules
- `source_id`: **Required, stable, immutable, unique within its owning brief** (e.g., `"msg-1"`, `"msg-2"`, or UUID; `"msg-1"` maps cleanly to the original v1.0 request).
- `sequence_no`: Positive integer (`1`, `2`, ...) ordering messages chronologically within the brief.
- `source_type`: Enum (`"initial_request" | "client_followup" | "clarification_reply"`).
- `text`: Exact verbatim message string — **never trimmed, CRLF-converted, or Unicode-normalized**.
- `sha256`: Server-computed lowercase hex SHA-256 of `text.encode("utf-8")`. Client-supplied hashes are never trusted as authoritative.
- `captured_at`: Server-assigned UTC ISO-8601 timestamp.
- `metadata`: Optional nullable JSON object for non-authoritative context (e.g., channel label such as `"email"` or `"whatsapp"`); must never alter `text` or `sha256`.

---

## C. Source-Specific Evidence References (PROPOSED — Not Implemented)

v1.1 extends `EvidenceRecord` additively with an optional `source_id` field (or paired `SourceEvidenceRef` view):

```json
{
  "source_id": "msg-2",
  "quote": "pay online",
  "start_offset": 27,
  "end_offset": 37,
  "verification_status": "VERIFIED",
  "verification_note": "Exact quote verified at supplied Unicode code-point span."
}
```

### Required Invariant (v1.1)
For any evidence record referencing a source in `sources[]`:
```python
source_by_id[evidence.source_id].text[evidence.start_offset:evidence.end_offset] == evidence.quote
```
Offsets remain zero-based, end-exclusive **Unicode code-point** indices into the **referenced source message**, never into a concatenated string of multiple messages.

### Error & Rejection Handling Rules
- **Missing `source_id` in v1.1 multi-source brief:** Reject validation / downgrade to `NEEDS_REVIEW` (`INVALID_OFFSETS` or new dedicated note). Never fall back blindly to `msg-1` when multiple sources exist.
- **Unknown `source_id` (not present in `sources[]`):** Reject as invalid reference; must never verify or remain `CONFIRMED`.
- **Duplicate `source_id` in `sources[]`:** Reject brief/payload at schema validation time.
- **Invalid offsets / wrong types / out-of-bounds:** Handled identically to Phase 2 `verifier.py` rules (returns `INVALID_OFFSETS` or `OFFSET_CORRECTED` only on unique exact match within the referenced source).
- **Hash mismatch:** If `sha256` does not match `sha256(source.text.encode("utf-8"))`, reject as an integrity error — do not verify evidence against a corrupted source.

---

## D. Backward Compatibility Strategy (Mandatory)

1. **Legacy fields retained:** `source_text` and `source_sha256` remain on `BriefResponse` in v1.1 and always reflect **source #1 (`initial_request`, `sequence_no == 1`)** unchanged.
2. **v1.0 → v1.1 mapping (single-source brief):**
   - Synthesize `sources = [{ source_id: "msg-1", sequence_no: 1, source_type: "initial_request", text: source_text, sha256: source_sha256, captured_at: created_at, metadata: null }]`.
   - Any legacy `EvidenceRecord` with `source_id` omitted/`null` resolves unambiguously to `"msg-1"` **only** when `len(sources) == 1`.
3. **v1.1 multi-source briefs:**
   - `source_text` / `source_sha256` continue to point to `"msg-1"` for legacy clients (never overwritten by follow-ups).
   - `sources[]` holds all messages in sequence order.
   - Evidence records from follow-up messages **must** carry explicit `source_id` (e.g., `"msg-2"`).
4. **Old API clients & stored v1.0 briefs:**
   - Existing v1.0 endpoints (`/api/briefs`, `/api/briefs/{id}`, `/api/briefs/{id}/generate`, `/api/briefs/{id}/history`) keep their exact v1.0 semantics.
   - New v1.1 capabilities expose `provider_metadata.schema_version = "1.1.0"` and live on additive endpoints under `/api/briefs/{id}/sources` and `/api/briefs/{id}/revisions` (not breaking v1.0 `extra="forbid"` consumers).
   - **Important compatibility note:** Because v1.0 Pydantic models use `extra="forbid"`, a strict v1.0 parser **will reject** unknown keys (`sources`, `source_id`). Therefore, v1.1 payloads should be served on explicit v1.1 endpoints or opt-in negotiation (e.g., versioned route or schema flag), never silently injected into strict v1.0 responses.
### Serialization, Versioning & Validation Decision
- **Concrete API versioning strategy:** Keep all existing v1.0 endpoints (`/api/briefs`, `/api/briefs/{id}`, `/api/briefs/{id}/generate`, `/api/briefs/{id}/history`) **strictly on v1.0.0 schema** (never inject `sources` or `source_id` into them, preserving `extra="forbid"` safety for strict v1.0 clients). Expose all v1.1 multi-source and revision capabilities strictly through **separate additive endpoints** (`/api/briefs/{id}/sources`, `/api/briefs/{id}/revisions/...`).
  - *Trade-off:* Slight route duplication over header-based version negotiation, in exchange for zero risk of breaking v1.0 clients and simpler caching/OpenAPI docs.
- **Validation invariant:** Legacy `source_text` == `sources[0].text` and `source_sha256` == `sources[0].sha256` must be enforced by validator when `sources` is populated.
- **Schema parity (v1.1):** In v1.1 JSON Schema, mirror Pydantic's `EvidenceRecord` cross-field checks (offsets both null or both non-null, and `end_offset > start_offset`). Do **not** modify frozen v1.0.0 schemas.

---

## E. Future Scope-Change Classifications (PROPOSED — Not Implemented)

Every change item links to: `previous_req_code` (if any), `new_req_code` (if any), `source_id`, verified `evidence[]`, and `decision_status` (`PROPOSED | NEEDS_CLARIFICATION | APPROVED | REJECTED | SUPERSEDED`).

| Classification | Definition | Example |
|---|---|---|
| `ADDED` | Explicit new requirement absent from the approved baseline, backed by verified non-tentative evidence | *"Customers should order through WhatsApp."* → `ADDED` (linked to `msg-2`) |
| `MODIFIED` | Explicit revision to an existing requirement's scope, constraint, budget, or deadline | *"Budget can go up to 40k if delivery tracking is included."* → `MODIFIED` linked to `BUD-001` (`is_conditional=true`, `NEEDS_CLARIFICATION`) |
| `REMOVED` | Explicit retraction/exclusion of an existing requirement | *"Actually, skip the logo."* → `REMOVED` linked to `REQ-003` (remains visible in history until approved; never hard-deleted) |
| `UNCHANGED` | Baseline requirement unaffected by the new source message | *"website for my bakery"* remains `UNCHANGED` after follow-up |
| `CONFLICT` | Direct contradiction between a new verified statement and an existing requirement/statement | `"No online payment"` (`msg-1`) vs. `"Customers should be able to pay online."` (`msg-2`) → `CONFLICT` preserving **both** source quotes until human decides |
| `UNCLEAR` | Tentative, conditional, or ambiguous follow-up wording | *"Maybe add delivery tracking later."* → `UNCLEAR` (must **never** silently become `CONFIRMED`) |

### Non-Negotiable Classification & Decision Ledger Rules
- A keyword alone must **never** determine classification.
- Tentative wording must **never** silently become a confirmed requirement.
- Conflicts remain unresolved (`CONFLICT` / `NEEDS_CLARIFICATION`) until a human approves a decision.
- Removed requirements remain visible in history and audit trail.
- Every proposed change links to verifiable source evidence in `sources[]`.
- **Decision ledger integrity:**
  - `actor_label` is **user-attested only — NOT authenticated identity** (no auth system exists in MVP).
  - Decision timestamps (`decided_at`, `created_at`) are server-assigned UTC ISO-8601 values.
  - Duplicate approval attempts on an already-`APPROVED` revision/change must be rejected cleanly (e.g., `409 Conflict`) or handled idempotently without mutating the approved snapshot.
  - Rejected changes remain permanently retrievable; a later decision supersedes the earlier decision by appending a new record/audit event without erasing history.

---

## F. Database Evolution (PROPOSED — No Models or Migrations Created)

Existing Phase 4 tables (`briefs`, `brief_generations`) remain intact and unedited.

Minimum additive future tables (**4 new tables**, 6 total with existing `briefs` + `brief_generations`):
1. **`source_messages`** (append-only, immutable)
   - `id` (`String(36)`, PK), `brief_id` (FK → `briefs.id`, `ON DELETE CASCADE`), `source_code` (`String(32)`, e.g., `"msg-1"`), `sequence_no` (`Integer`), `source_type` (`String(32)`), `source_text` (`Text`), `source_sha256` (`String(64)`), `metadata_json` (`JSON`, nullable), `captured_at` (`DateTime(timezone=True)`).
   - **Constraints:** `UNIQUE(brief_id, source_code)`, `UNIQUE(brief_id, sequence_no)`.
   - **Why kept:** Required for immutable append-only source provenance and independent UTF-8 SHA-256 verification.
2. **`brief_revisions`** (versioned baseline snapshots)
   - `id` (`String(36)`, PK), `brief_id` (FK → `briefs.id`, `ON DELETE CASCADE`), `parent_revision_id` (nullable self-FK), `source_message_id` (FK → `source_messages.id`, `ON DELETE RESTRICT`), `version_number` (`Integer`), `status` (`PROPOSED | NEEDS_CLARIFICATION | APPROVED | REJECTED | SUPERSEDED`), `brief_snapshot_json` (`JSON`), `created_at`, `decided_at`.
   - **Constraints:** `UNIQUE(brief_id, version_number)`.
   - **Why kept:** Preserves immutable `APPROVED` baseline snapshots and lineage separately from initial generation history.
3. **`requirement_changes`** (evidence-linked delta records)
   - `id` (`String(36)`, PK), `revision_id` (FK → `brief_revisions.id`, `ON DELETE CASCADE`), `change_type` (`ADDED | MODIFIED | REMOVED | UNCHANGED | CONFLICT | UNCLEAR`), `previous_req_code` (nullable), `new_req_code` (nullable), `is_conditional` (`Boolean`), `source_message_id` (FK → `source_messages.id`, `ON DELETE RESTRICT`), `evidence_json` (`JSON`), `impacted_deliverable_ids_json` (`JSON`), `decision_status` (`String(32)`), `decision_note` (`Text`, nullable).
   - **Why kept:** Enables FK integrity to `source_messages`, per-change decision state transitions, and duplicate-approval guards without brittle JSON-array patching.
4. **`change_audit_events`** (append-only decision ledger)
   - `id` (`String(36)`, PK), `brief_id` (FK → `briefs.id`, `ON DELETE CASCADE`), `revision_id` (FK → `brief_revisions.id`, `ON DELETE CASCADE`), `change_id` (nullable FK → `requirement_changes.id`, `ON DELETE SET NULL`), `actor_label` (`String(64)` — user-attested, **not** authenticated), `action` (`String(64)`), `previous_state`, `new_state`, `reason` (`Text`, nullable), `created_at`.
   - **Why kept:** Guarantees immutable append-only auditability where later decisions supersede earlier ones without erasure.

*Deletion note:* `ON DELETE RESTRICT` on `source_message_id` prevents deleting a source message while revisions or changes reference it. Note that SQLite requires `PRAGMA foreign_keys=ON` (already enabled in `backend/app/db/base.py`).

### Migration & Rollback Considerations
- **Backfill step:** For each existing `briefs` row, insert `source_messages` row `"msg-1"` (`sequence_no=1`) copying exact `source_text` and `source_sha256` without alteration.
- **SQLite / PostgreSQL compatibility:** Keep `String(36)` PKs, `Text`, `JSON`, `DateTime(timezone=True)`, explicit FK/index names, and `%`-escaped `DATABASE_URL` in `alembic/env.py`.
- **Safe rollback:** Additive tables can be dropped in reverse FK order (`change_audit_events` → `requirement_changes` → `brief_revisions` → `source_messages`) without losing existing `briefs` or `brief_generations` data.

---

## G. API Evolution (PROPOSED — Not Implemented)

Keep all Phase 4 routes unchanged. Future additive endpoints:
- `POST /api/briefs/{brief_id}/sources` — Ingest immutable follow-up message (computes SHA-256, assigns next `source_id` / `sequence_no`).
- `GET /api/briefs/{brief_id}/sources` — List all immutable messages for the brief.
- `POST /api/briefs/{brief_id}/revisions/diff` — Compare new source message against latest approved baseline and emit `PROPOSED` / `NEEDS_CLARIFICATION` revision with `requirement_changes`.
- `GET /api/briefs/{brief_id}/revisions` — List all brief revisions/versions.
- `GET /api/briefs/{brief_id}/revisions/{revision_id}` — Retrieve a specific revision snapshot and change list.
- `POST /api/briefs/{brief_id}/revisions/{revision_id}/changes/{change_id}/decision` — Approve, reject, or request clarification on one change item (appends audit event).
- `POST /api/briefs/{brief_id}/revisions/{revision_id}/approve` — Promote an unblocked revision to a new immutable `APPROVED` baseline version.

---

## H. Phase 5 Integration Constraints

### Phase 5 MUST do (using existing v1.0 endpoints)
- Create a brief from one original request (`POST /api/briefs`).
- Trigger generation (`POST /api/briefs/{id}/generate`) and display actual backend output (removing production fixture paths).
- Load persisted briefs (`GET /api/briefs`, `GET /api/briefs/{id}`) and generation history (`GET /api/briefs/{id}/history`).
- Render honest loading, empty, and error states matching `ApiErrorResponse`.
- Implement **Unicode code-point → UTF-16 highlighting** in `SourceTextViewer` (per `docs/UNICODE_OFFSETS.md`) so emoji/non-BMP characters highlight accurately.
- **Phase 5 editing decision (FINALIZED):** Keep inline edits **local-only draft state** in Phase 5, clearly labelled *"Local edit — not persisted to server"*, with working client-side Markdown/JSON export. Do **not** add `PATCH /api/briefs/{id}` or approval endpoints in Phase 5; this keeps generated snapshots immutable, avoids premature overlap with Phases 8–9 approval semantics, and keeps Phase 5 small and reliable for Round 2.

### Phase 5 MUST NOT prematurely implement
- Multi-source follow-up message ingestion (`POST /sources`).
- Scope-change diffing or classification.
- Change approval/rejection or conflict resolution workflows.
- Multi-version revision history UI.

### Future-Compatibility Preservations for Phase 5
- Keep `SourceTextViewer` parameterized by `(sourceText, activeEvidence)` rather than coupling directly to a single global brief string, so v1.1 can simply pass `sourcesById[activeEvidence.source_id].text`.
- Preserve `req_code` and `related_req_codes` intact in UI state and exports.
- Never rewrite or trim `source_text` on the client before submitting to `POST /api/briefs`.
- Keep all API calls isolated in a dedicated `frontend/src/lib/api.ts` module.

---

## I. Acceptance Criteria for Future v1.1 Implementation

1. A brief stores multiple immutable `sources[]` with unique, stable `source_id`s and independent server-computed UTF-8 SHA-256 digests.
2. Evidence records in multi-source briefs require a valid `source_id`; unknown/duplicate/missing IDs are rejected or downgraded to `NEEDS_REVIEW`.
3. `source_by_id[ev.source_id].text[ev.start_offset:ev.end_offset] == ev.quote` holds for every `VERIFIED` / `OFFSET_CORRECTED` record using Unicode code-point offsets.
4. Existing v1.0 single-source briefs, API endpoints, and `brief_generations` history continue to validate and respond without breaking changes.
5. Hash mismatch between stored text and digest fails integrity validation loudly.
6. Original source messages remain immutable across every revision, edit, approval, and rejection.
7. Each change classification (`ADDED`, `MODIFIED`, `REMOVED`, `UNCHANGED`, `CONFLICT`, `UNCLEAR`) preserves exact evidence links; tentative statements never become `CONFIRMED`; conflicts remain unresolved until human decision; removed items remain visible in history.
8. Alembic migration upgrades cleanly from Phase 4 schema (`0001_initial`), backfills `"msg-1"`, and downgrades cleanly without corrupting existing `briefs` or `brief_generations`.

---

## J. Architecture Decisions, Risks & Unresolved Questions

### Decisions Finalized in This Design
- v1.1 evolves **additively** (`sources[]` + optional `source_id` on evidence) while keeping legacy `source_text` / `source_sha256` pointing to `"msg-1"`.
- **API versioning:** Separate additive v1.1 endpoints (`/sources`, `/revisions`); existing v1.0 endpoints never emit unknown keys into strict `extra="forbid"` clients.
- **Database design:** 4 additive tables (`source_messages`, `brief_revisions`, `requirement_changes`, `change_audit_events`) with explicit `UNIQUE` constraints and `ON DELETE RESTRICT` on source provenance FKs.
- **Phase 5 editing:** Local-only draft edits with honest unsaved indicator and client-side exports (no `PATCH` or approval semantics in Phase 5).
- **Decision ledger:** `actor_label` is user-attested (not authenticated); duplicate approvals are rejected/idempotent; rejected changes remain permanently retrievable.
- Backend offsets stay **zero-based, end-exclusive Unicode code-point indices** scoped to the referenced `source_id`.
- No speculative auth, vector DB, RAG, or multi-agent orchestration.

### Remaining Open Questions (For Later Phases Only — Do Not Block Phase 5)
1. **Rule-based vs. Gemini-assisted change classification:** Threshold for when Gemini proposes candidate change mappings (with Python remaining authoritative for verification) should be measured in the Phase 10 evaluation benchmark.
2. **PostgreSQL runtime verification:** Must be executed against an actual PostgreSQL instance before claiming production migration compatibility (Phase 6).

### Explicit Non-Goals
- No changes to v1.0 schema, Pydantic models, TypeScript types, DB models, or API routes in Phase 4.5.
- No Gemini calls, no multi-source ingestion, no diff engine, and no approval UI implemented here.

### Recommended Future Implementation Order
1. **Phase 5:** Integrate Phase 4 backend with Phase 1 frontend + UTF-16 highlighting + remove production fixtures.
2. **Phase 6:** Deploy rules-only end-to-end MVP (Vercel + Render + verified PostgreSQL).
3. **Phase 7:** Add optional Gemini candidate-extraction adapter behind existing verifier.
4. **Phase 8:** Implement v1.1 `sources[]`, `source_messages`, and follow-up change detection.
5. **Phase 9:** Implement deliverable impact propagation, approval state machine, and audit trail.
6. **Phase 10:** Reproducible evaluation harness and honest baseline comparison.
