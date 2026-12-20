# BriefReady — Frozen Round 2 API Contract (`v1.0.0`)

Single source of truth for Frontend (`v0` / Next.js) and Backend (`FastAPI`).

Companion artifacts:
- JSON Schema: [`docs/brief-response.schema.json`](./brief-response.schema.json)
- TypeScript types: [`frontend/src/lib/types.ts`](../frontend/src/lib/types.ts)
- Pydantic models: [`backend/app/schemas/brief.py`](../backend/app/schemas/brief.py)

---

## 1. Core Invariants

1. **Immutable Source Text:** `source_text` and `source_sha256` are set at generation time and **never** modified by `PATCH /api/briefs/{id}`.
2. **Zero-Based End-Exclusive Offsets:** Every verified span satisfies:
   ```python
   source_text[start_offset:end_offset] == quote
   ```
   When verification fails or offsets are invalid/ambiguous, offsets are `null` (or unverified) and the status reflects the failure.
3. **Four Status Categories:**
   - `CONFIRMED` (`requirements[]`) — Must contain at least one `VERIFIED` or `OFFSET_CORRECTED` evidence record with valid offsets.
   - `UNCLEAR` (`requirements[]`) — Mentioned in source text, but too ambiguous to implement without clarification.
   - `NEEDS_REVIEW` (`requirements[]`) — Evidence failed verification, matched ambiguously, or requires human judgment.
   - `MISSING` (`missing_info[]`) — Absent information. Intentionally excluded from `requirements[]` so it can never carry fabricated source evidence.
4. **Priority Tiers (Round 2):** Clarification questions carry `priority_tier`:
   - `P1` — Critical scope, deadline, budget, and blockers.
   - `P2` — Feature details, content responsibility, revisions.
   - `P3` — Design preferences and lower-impact polish.
5. **No Secrets / No Mock in Production:** `provider_metadata` exposes only `provider_name`, `model_name`, and `schema_version`.

---

## 2. Endpoints

### `GET /api/health`
Returns service liveness, DB connectivity, and active provider mode (never secrets).

### `POST /api/briefs/generate`
- **Request:** `GenerateBriefRequest` (`source_text`: 1..10,000 chars, optional `title`).
- **Response:** `201 Created` → `BriefResponse`.
- **Errors:** `422` validation error, `502` malformed AI response/provider failure, `503` provider unavailable/rate limited.

### `GET /api/briefs/{id}`
- **Response:** `200 OK` → `BriefResponse`.
- **Errors:** `404` not found, `422` invalid UUID.

### `PATCH /api/briefs/{id}`
- **Request:** `UpdateBriefRequest` (subset of editable fields; `source_text` and `source_sha256` are rejected if sent).
- **Response:** `200 OK` → updated `BriefResponse`.

### `POST /api/briefs/{id}/approve`
- **Response:** `200 OK` → `BriefResponse` with `status: "approved"` and non-null `approved_at`.

### `GET /api/briefs/{id}/export?format=md|json`
- **Response:** `200 OK` — downloadable Markdown (`text/markdown`) or JSON (`application/json`) containing evidence quotes, offsets, and statuses.

---

## 3. Standard Error Shape

All non-2xx API responses return `ApiErrorResponse`:

```json
{
  "error": {
    "code": "PROVIDER_ERROR",
    "message": "Human-readable message suitable for display.",
    "details": null
  }
}
```
