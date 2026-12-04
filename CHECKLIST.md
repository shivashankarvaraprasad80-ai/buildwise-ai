# BuildWise AI — Verification & Feature Completion Checklist

> Updated after live PostgreSQL 17 migration, live Gemini 2.5 Flash verification, and full-stack restart persistence testing.

## 1. Completed & Verified Items

- [x] **PostgreSQL 17 Integration & Migrations:**
  - Connected to `PostgreSQL 17.11 on x86_64-windows` (`buildwise_ai` on `localhost:5432`, dialect `postgresql`, driver `psycopg`).
  - Applied `python -m alembic upgrade head` (`20261129_0001` → `20261203_0002 (head)`).
  - Verified all **21 application tables** (+ `alembic_version`), **39 foreign keys**, **45 indexes**, idempotent migration re-run, and SQLAlchemy transaction rollback.
  - Confirmed zero SQLite usage in the live application (`backend/app/db/session.py` uses PostgreSQL only; SQLite remains strictly in isolated `backend/tests/conftest.py`).
- [x] **Authentication, CRUD & Restart Persistence:**
  - Verified registration, login, project creation, house plans, cost estimates, material recommendations, 3D Studio models, monitoring tasks/expenses, and AI chat persistence through Vite proxy (`http://127.0.0.1:5173/api/v1`) across a backend server restart.
  - Cleaned up temporary QA user (`pg_verify@buildwise.ai`) after verification.
- [x] **Live Gemini AI Integration:**
  - Verified live calls to `gemini-2.5-flash` from `backend/.env` for both conversational Q&A (`/api/v1/assistant/chat`) and 3D Studio design modification (`apply_ai_design_modification`).
- [x] **Frontend Build & Optimization:**
  - `npm run build` (`tsc -b && vite build`) passed cleanly (`2610 modules`, code-split entry chunk `27.73 kB`).
- [x] **Backend Unit & Integration Suite:**
  - `pytest -v` passed (**12 passed** across Auth, Dashboard, Modules 1–5, and 3D Construction Studio).
- [x] **Live Servers Running:**
  - Frontend: `http://127.0.0.1:5173` (`GET /` → `200`)
  - Backend: `http://127.0.0.1:8000` (`GET /api/v1/health` → `200`, `database: connected`, `llm_configured: true`)

## 2. Remaining Manual Verification

- [ ] **Interactive Browser DOM Walkthrough:** Automated Chrome DevTools MCP is unavailable in this environment; verify visual layout & WebGL 3D rendering interactively at `http://127.0.0.1:5173`.
