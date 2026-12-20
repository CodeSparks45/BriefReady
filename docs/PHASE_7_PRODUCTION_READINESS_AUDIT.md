# BriefReady — Phase 7 Production-Readiness Audit

> **Branch:** `feat/phase-7-qa-deployment-submission` (base: `35bc8b5143a925b8b73fdd0ef90427b4b0c3de0f`)
> **Scope:** Audit of configuration, PostgreSQL readiness, security boundaries, error handling, CORS, Gemini lifecycle, and frontend resilience.

## Findings & Actions

| Severity | Area | Finding | Status |
|---|---|---|---|
| **High** | PostgreSQL driver | `psycopg[binary]` was commented out in `backend/requirements.txt`, which would fail deployment against PostgreSQL. | **Fixed** (enabled `psycopg[binary]>=3.2,<4.0`) |
| **High** | PostgreSQL URL scheme | Managed providers (Render/Neon/Supabase) often emit `postgres://` or `postgresql://`; SQLAlchemy needs `postgresql+psycopg://` for psycopg 3. | **Fixed** (`normalize_database_url` added in `config.py` and applied in `alembic/env.py`, preserving `%` escaping) |
| **High** | Backend cold starts | Frontend `api.ts` default timeout was `15000 ms`, which can prematurely abort free-tier Render wake-ups (30–50s). | **Fixed** (increased to `45000 ms`) |
| **High** | No deployment blueprint | Repo lacked declarative backend+DB deployment config running migrations automatically before `uvicorn`. | **Fixed** (added `render.yaml` running `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`) |
| **High** | Security / public demo | MVP has **no authentication or multi-user isolation**. Any visitor with the public URL can list/read briefs created on that demo instance. | **Documented boundary** (use synthetic demo data only; no rushed insecure auth added) |
| **Medium** | PostgreSQL runtime test | `psql` and `docker` are not installed locally, and no cloud Postgres credentials are provided in this environment. | **BLOCKED (user action)** — SQLite verified; live Postgres migration must run on Render/managed DB |
| **Medium** | Live Gemini smoke test | `GEMINI_API_KEY` is not set in this environment. Default model is active (`gemini-3.5-flash-lite`); fallback to `rules-engine` is verified via mocks. | **NOT TESTED** (user must supply key if enabling Gemini in prod) |
| **Low** | Upstream deprecation warning | `starlette.testclient` logs a benign `httpx2` deprecation warning during `pytest`. | Accepted (upstream dependency warning; no runtime impact) |

## Verified Safeguards
- **Secrets & env files:** Zero `.env`, `.env.local`, `.db`, or API keys tracked in Git. `GEMINI_API_KEY` is backend-only.
- **CORS:** Explicitly driven by `CORS_ORIGINS` env var (`allow_credentials=False`). Set to exact deployed Vercel origin in production.
- **Error responses:** Frozen `ApiErrorResponse` JSON envelope; no SQL errors, stack traces, or raw source text exposed.
- **Frozen v1.0 contract:** Unchanged (`docs/API_CONTRACT.md`, `docs/brief-response.schema.json`, `backend/app/schemas/brief.py`, `frontend/src/lib/types.ts`).
- **Evidence integrity:** Phase 2 verifier remains authoritative; AI-derived requirements default to `NEEDS_REVIEW`; cue warnings and ASCII/Devanagari numeric/currency checks enforced.
