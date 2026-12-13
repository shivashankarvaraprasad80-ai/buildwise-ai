# BuildWise AI — Production Deployment Guide (Vercel + Render + Managed PostgreSQL)

This guide covers deploying **BuildWise AI** using:
- **Frontend:** Vercel (`frontend/`)
- **Backend:** Render Python Web Service (`backend/`)
- **Database:** Render Managed PostgreSQL (`buildwise-ai-db`)
- **Site Photograph Storage:** Temporary local backend container storage (`UPLOAD_DIR=uploads`) with metadata persisted in PostgreSQL
- **Intelligence Engine:** 100% LLM-free PostgreSQL Full-Text Knowledge Base, deterministic engineering calculators, and classical computer-vision inspection (`Pillow` + `NumPy`)

> **Important Note on Temporary Photo Storage:** On Render free/standard containers without an attached Render Disk, files stored in `backend/uploads/` persist during active container uptime and are cleared when the service redeploys or restarts. Missing files are handled cleanly (`404` / `"Unable to load image"`) without crashing the app, while PostgreSQL metadata and all project records remain intact.

---

## 1. Push Updated Configuration to Your GitHub Repository

Ensure secrets (`.env`, `backend/.env`, `frontend/.env`), `.venv/`, `node_modules/`, and `backend/uploads/*` remain ignored (already configured in `.gitignore`).

```powershell
cd "c:\Users\Shiva Shankar\OneDrive\Desktop\Buildwise Ai"
git status
git add .
git commit -m "Use local backend upload storage and simplify Render deployment"
git push origin main
```

---

## 2. Deploy Backend & Managed PostgreSQL on Render

`render.yaml` at the project root creates **only** the FastAPI web service (`buildwise-ai-api`) and Managed PostgreSQL database (`buildwise-ai-db`):

1. Go to **Render Dashboard → New → Blueprint** and connect your GitHub repository (`buildwise-ai`).
2. Render detects `render.yaml` and automatically provisions:
   - Managed PostgreSQL database `buildwise-ai-db` (`buildwise_ai`)
   - Python Web Service `buildwise-ai-api` (`rootDir: backend`):
     - **Build:** `pip install -r requirements.txt`
     - **Start:** `python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT` (automatically converts Render's `DATABASE_URL` to `postgresql+psycopg://` and applies all Alembic migrations cleanly)
     - **Health check:** `/api/v1/health`
3. Fill in the prompted Render environment variables (**buildwise-ai-api → Environment**):
   - **`FRONTEND_APP_URL`** *(temporary until Vercel deploys)*: Set to `http://localhost:5173`, then update to your live `https://<your-app>.vercel.app` URL right after Step 3.
   - **`BACKEND_CORS_ORIGINS`** *(temporary until Vercel deploys)*: Set to `http://localhost:5173`, then update to your live `https://<your-app>.vercel.app` URL right after Step 3.
4. *(Optional)* **Email Password Recovery (`SMTP_*`):** SMTP is **optional**. Login, registration, and all construction modules work without it. If you want **Forgot Password** to send reset emails, also add `SMTP_HOST`, `SMTP_PORT` (`587`), `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL` in Render Environment Variables.
5. Verify Render deployment is live by visiting `https://<your-render-service>.onrender.com/api/v1/health` and checking `"status": "ok"` and `"database": "connected"`.

---

## 3. Deploy Frontend on Vercel

`frontend/vercel.json` is configured with SPA rewrites so refreshing routes like `/monitoring`, `/studio`, `/login`, or `/reset-password` never returns `404`.

1. Go to **Vercel Dashboard → Add New → Project** and import your `buildwise-ai` GitHub repository.
2. Configure:
   - **Framework Preset:** Vite
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api/v1`
4. Click **Deploy** and note your live Vercel URL (e.g. `https://buildwise-ai.vercel.app`).
5. Return to **Render → buildwise-ai-api → Environment** and update:
   - `FRONTEND_APP_URL` = `https://<your-vercel-domain>.vercel.app`
   - `BACKEND_CORS_ORIGINS` = `https://<your-vercel-domain>.vercel.app`
   Render automatically restarts with production CORS active.

---

## 4. Optional: Backing Up Local PostgreSQL Data Safely

Your local PostgreSQL 17 database (`localhost:5432/buildwise_ai`) is never modified by deploying to Render. To back up local records cleanly:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -U postgres -d buildwise_ai -F c -f buildwise_local_backup.dump
```

---

## 5. Updating After Future Code Changes

```powershell
cd "c:\Users\Shiva Shankar\OneDrive\Desktop\Buildwise Ai"
git add .
git commit -m "Describe your change"
git push origin main
```

Vercel rebuilds the frontend automatically, and Render rebuilds the backend, runs `python -m alembic upgrade head`, and restarts Uvicorn.
