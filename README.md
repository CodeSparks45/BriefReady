# BriefReady

**From Vague Requests to Clear, Evidence-Backed Project Briefs.**

> *"BriefReady does not turn assumptions into facts. It turns uncertainty into questions."*

BriefReady converts informal client project requests into structured, evidence-backed project briefs using a deterministic Python rules engine and evidence verifier.

---

## Current Architecture (Phase 5 Integrated)

- **Frontend (`frontend/`):** Next.js (App Router), React, TypeScript, Tailwind CSS.
  - Connects directly to the FastAPI backend via a typed API client (`frontend/src/lib/api.ts`).
  - Converts backend Python **Unicode code-point** offsets to JavaScript **UTF-16** indices (`frontend/src/lib/unicode.ts`) for accurate evidence highlighting including emoji and Devanagari.
  - Supports **local-only draft editing** (clearly labeled *"Local edit — not persisted to server"*, with one-click *Discard local edits*) and client-side Markdown/JSON export.
- **Backend (`backend/`):** Python, FastAPI, Pydantic (frozen v1.0.0 contract), SQLAlchemy 2.x, Alembic.
  - Deterministic evidence verifier (`backend/app/services/verifier.py`).
  - Deterministic rules-based brief generator (`backend/app/services/brief_generator.py`).
  - Optional Gemini structured-output provider (`backend/app/services/ai/`) via `google-genai` SDK with deterministic `rules-engine` fallback.
  - Persists briefs (`briefs`) and immutable generation snapshots (`brief_generations`).

---

## Local Development Setup

### 1. Backend (FastAPI)

```bash
cd backend
python -m pip install -r requirements.txt
# Copy backend/.env.example to backend/.env if overriding defaults
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)

```bash
cd frontend
cp .env.example .env.local
# Ensure NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev
```

Open `http://localhost:3000`. The FastAPI backend **must be running** for creating, generating, listing, and inspecting briefs.

---

## Environment Variables

### Backend (`backend/.env.example`)
- `BRIEFREADY_ENV` (default: `development`)
- `DATABASE_URL` (default: `sqlite:///./briefready_dev.db`)
- `CORS_ORIGINS` (default: `http://localhost:3000`)
- `MAX_SOURCE_CHARS` (default: `10000`)
- `GENERATION_PROVIDER` (`rules-engine` default, or `gemini`)
- `GEMINI_API_KEY` (required only when `GENERATION_PROVIDER=gemini`)
- `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`)
- `GEMINI_TIMEOUT_SECONDS` (default: `20`)
- `GEMINI_MAX_RETRIES` (default: `1`)

### Frontend (`frontend/.env.example`)
- `NEXT_PUBLIC_API_BASE_URL` (placeholder: `http://localhost:8000`)

Never commit `.env`, `.env.local`, or `.db` files.

---

## Deployment (Ready to Launch)

A declarative Render Blueprint ([`render.yaml`](./render.yaml)) provisions the FastAPI backend and managed PostgreSQL database (`alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`).

1. **Backend (Render):** New → Blueprint → connect `CodeSparks45/BriefReady`. Set `CORS_ORIGINS` to your exact Vercel URL. Keep `GENERATION_PROVIDER=rules-engine` (default) or add `GEMINI_API_KEY` and set `GENERATION_PROVIDER=gemini`.
2. **Frontend (Vercel):** Import `CodeSparks45/BriefReady`, set Root Directory to `frontend`, add `NEXT_PUBLIC_API_BASE_URL=https://<render-api>.onrender.com`, and deploy.
3. Verify `GET /api/health` returns `200 OK` and test creating a brief in an incognito browser.

See [`docs/PHASE_7_DEPLOYMENT_AND_QA_REPORT.md`](./docs/PHASE_7_DEPLOYMENT_AND_QA_REPORT.md) and the Round 2 submission PDF at [`docs/submission/BriefReady_Round2_Submission.pdf`](./docs/submission/BriefReady_Round2_Submission.pdf).

---

## Testing & Verification

### Backend
```bash
python -m pytest -v
```

### Frontend
```bash
cd frontend
npm test
npm run typecheck
npm run lint
npm run build
```

---

## Known Limitations

- **Gemini live smoke test:** Code supports `GENERATION_PROVIDER=gemini` with automatic fallback to `rules-engine` on errors, timeouts, rate limits, invalid JSON, or missing credentials. Live Gemini API calls are **NOT TESTED** without a configured `GEMINI_API_KEY`.
- **Local-only draft editing:** Inline edits live in browser memory and do not update the server (`PATCH` is intentionally excluded from Phase 5). Export to Markdown/JSON to keep a copy.
- **No authentication or multi-user isolation:** Demo MVP API — do not deploy with confidential client data without adding auth and tenant scoping.
- **PostgreSQL runtime verification pending:** Only SQLite has been runtime-verified locally; PostgreSQL migrations should be verified in the deployment environment.
- **Scope-change versioning not yet implemented:** Multi-source follow-ups, diffing, conflict resolution, and approvals belong to later roadmap phases (see `docs/V1_1_CONTRACT_EVOLUTION.md`).
