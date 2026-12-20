# BriefReady — Phase 7 Deployment & QA Report

## Honest Status Summary

| Workstream | Status | Evidence |
|---|---|---|
| Production-readiness audit & blocker fixes | **Implemented & Locally Verified** | `docs/PHASE_7_PRODUCTION_READINESS_AUDIT.md`, `render.yaml`, URL normalizer, `psycopg[binary]`, timeout bump |
| Backend QA (`python -m pytest -q`) | **PASS (Locally Verified)** | `145 passed, 1 warning` (exact run logged in final report) |
| Frontend QA (`npm test`, `tsc`, `eslint`, `next build`) | **PASS (Locally Verified)** | All 4 gates exit 0 |
| Interactive browser E2E (Tests A–H) | **PASS (Locally Verified in Phase 5)** | Real FastAPI + SQLite + Next.js on `http://localhost:3000`; screenshot embedded in Round 2 PDF |
| PostgreSQL runtime & migration verification | **BLOCKED (User Action)** | `psql`, `docker`, and cloud DB credentials unavailable locally |
| Public Render + Vercel deployment | **BLOCKED (User Action)** | No Render/Vercel CLI or account session available locally |
| Public URL E2E verification | **NOT TESTED** | Depends on user completing Render & Vercel deployment |
| Live Gemini API smoke test | **NOT TESTED** | `GEMINI_API_KEY` not set locally; mocked tests & fallback verified |

## Deployment Topology (Ready to Launch)

- **Backend + PostgreSQL (`render.yaml`):**
  1. Sign in to [Render](https://render.com) → **New → Blueprint** → select `CodeSparks45/BriefReady`.
  2. Render provisions `briefready-db` (PostgreSQL) and `briefready-api` (Python FastAPI, `rootDir: backend`).
  3. Build installs `backend/requirements.txt` (includes `psycopg[binary]` and `google-genai`).
  4. Start runs `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
  5. Set `CORS_ORIGINS` to your exact Vercel URL (e.g. `https://briefready.vercel.app`).
  6. Keep `GENERATION_PROVIDER=rules-engine` for zero-cost reliable judging, **or** set `GEMINI_API_KEY` + `GENERATION_PROVIDER=gemini` (model `gemini-3.5-flash-lite`; falls back deterministically to `rules-engine` on any error).
- **Frontend (Vercel):**
  1. Sign in to [Vercel](https://vercel.com) → **Add New → Project** → import `CodeSparks45/BriefReady`.
  2. Set **Root Directory** to `frontend`.
  3. Add Environment Variable: `NEXT_PUBLIC_API_BASE_URL=https://<your-render-api>.onrender.com`.
  4. Deploy, then update Render's `CORS_ORIGINS` with the final `https://...vercel.app` URL and verify `GET /api/health` + end-to-end creation in an incognito window.

## Security & Public-Demo Boundaries
- **No authentication / multi-user isolation:** Public demo instance — use synthetic sample requests only.
- **No secrets in frontend or Git:** Only `NEXT_PUBLIC_API_BASE_URL` reaches the browser.
- **Local-only draft editing:** Inline edits remain in browser memory and do not mutate server snapshots.
