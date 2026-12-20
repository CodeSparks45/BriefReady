# BriefReady — Phase 4: Backend API & Persistence

FastAPI + SQLAlchemy 2.x + Alembic backend connecting the Phase 3 deterministic rules engine to persistent storage without modifying the frozen v1.0.0 `BriefResponse` contract.

## Architecture Overview

- `backend/app/main.py` — FastAPI app factory, CORS middleware, lifespan engine cleanup, safe JSON error handlers (`ApiErrorResponse`).
- `backend/app/config.py` — Environment-based settings (`DATABASE_URL`, `CORS_ORIGINS`, `MAX_SOURCE_CHARS`, `BRIEFREADY_ENV`).
- `backend/app/schemas/api.py` — Additive request/response schemas for persistence & history (`app/schemas/brief.py` remains untouched).
- `backend/app/db/` — SQLAlchemy 2.x engine factory (with `PRAGMA foreign_keys=ON` for SQLite), ORM models, and parameterized repository.
- `backend/app/api/routes/` — Health check and brief/history routes.
- `backend/alembic/` — Schema migrations compatible with SQLite and PostgreSQL.

## Database Schema (Minimal Phase 4 Scope)

1. **`briefs`**
   - `id` (`String(36)`, PK)
   - `title` (`String(200)`, nullable)
   - `status` (`String(32)`, default `"draft"`)
   - `source_text` (`Text`, immutable original request)
   - `source_sha256` (`String(64)`, indexed, server-computed UTF-8 digest)
   - `latest_response_json` (`JSON`, nullable)
   - `created_at`, `updated_at` (`DateTime(timezone=True)`)

2. **`brief_generations`**
   - `id` (`String(36)`, PK)
   - `brief_id` (`String(36)`, FK → `briefs.id`, `ON DELETE CASCADE`, indexed)
   - `source_sha256` (`String(64)`)
   - `provider_name` (`String(64)`)
   - `generation_status` (`String(32)`)
   - `response_snapshot_json` (`JSON`, validated frozen `BriefResponse`)
   - `created_at` (`DateTime(timezone=True)`)
   - Composite index: `ix_brief_generations_brief_created (brief_id, created_at)`

Future scope-change tables (`source_messages`, `requirement_changes`, approval audit trail) are intentionally excluded from Phase 4.

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and customize:

| Variable | Default | Purpose |
|---|---|---|
| `BRIEFREADY_ENV` | `development` | Environment label returned by `/api/health` |
| `DATABASE_URL` | `sqlite:///./briefready_dev.db` | SQLAlchemy connection URL (SQLite locally, PostgreSQL in production) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins |
| `MAX_SOURCE_CHARS` | `10000` | Server-enforced max source length |

## Local Setup & Migrations

```bash
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## API Endpoints

| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/health` | Liveness, DB check, active engine | `200` |
| `POST` | `/api/briefs` | Store immutable source text + compute SHA-256 | `201`, `413`, `422` |
| `GET` | `/api/briefs` | List persisted briefs with generation counts | `200`, `422` |
| `GET` | `/api/briefs/{brief_id}` | Retrieve brief, source, and latest snapshot | `200`, `404`, `422` |
| `POST` | `/api/briefs/{brief_id}/generate` | Run `generate_initial_brief`, append history snapshot, return frozen `BriefResponse` | `200`, `404`, `422` |
| `GET` | `/api/briefs/{brief_id}/history` | List all generation records for a brief | `200`, `404`, `422` |
| `GET` | `/api/briefs/{brief_id}/history/{generation_id}` | Retrieve one historical `BriefResponse` snapshot | `200`, `404`, `422` |

### Example Flow

```bash
# 1. Create brief
curl -X POST http://localhost:8000/api/briefs \
  -H "Content-Type: application/json" \
  -d '{"title":"Bakery Site","source_text":"Need a modern website for my bakery."}'

# 2. Generate initial brief (appends to history)
curl -X POST http://localhost:8000/api/briefs/<BRIEF_ID>/generate

# 3. Inspect generation history
curl http://localhost:8000/api/briefs/<BRIEF_ID>/history
```

## Error Behavior

All errors use the frozen `ApiErrorResponse` JSON envelope:

```json
{
  "error": {
    "code": "BRIEF_NOT_FOUND",
    "message": "Requested brief does not exist.",
    "details": null
  }
}
```

SQL errors, stack traces, secrets, and raw source text are never returned in API error payloads or logged unnecessarily.

## Testing

```bash
python -m pytest -v
```

Integration tests run against isolated temporary SQLite databases created per test (never a production DB), including Alembic `upgrade head` → `downgrade base` → `upgrade head`.

## Known Limitations & Verification Status

- **PostgreSQL status:** Models and Alembic migrations use portable SQLAlchemy 2.x types and `alembic/env.py` escapes `%` in `DATABASE_URL` for URL-encoded passwords. However, **only SQLite has been runtime-verified in this environment** (`psql` and `docker` are not installed locally). Verify `alembic upgrade head` against your target PostgreSQL instance during Phase 6 deployment (`pip install "psycopg[binary]>=3.2,<4.0"` and use `postgresql+psycopg://...`).
- **Concurrency:** Each `POST /api/briefs/{id}/generate` creates a new `brief_generations` row inside a transaction, so concurrent calls cannot overwrite each other's history snapshot. Under concurrent writes, the last commit determines `briefs.latest_response_json`.
- **No authentication or multi-user isolation:** This is an MVP demo API; do not deploy with confidential client data without adding auth and tenant scoping.
- No Gemini provider yet (runs Phase 3 `rules-engine`).
- No follow-up scope-change versioning or deliverable impact propagation yet (Phases 8–9).
