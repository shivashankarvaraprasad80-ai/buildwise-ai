# BuildWise AI — Production Deployment Guide (Vercel + Render + Managed PostgreSQL + Object Storage)

This guide covers deploying **BuildWise AI** using:
- **Frontend:** Vercel (`frontend/`)
- **Backend:** Render Web Service (`backend/`)
- **Database:** Render Managed PostgreSQL
- **Site Photograph Storage:** S3-compatible private bucket (Cloudflare R2 recommended free tier, AWS S3, or Supabase S3)
- **AI:** Google Gemini API (backend-only)

---

## 1. Prepare GitHub Repository (Windows PowerShell)

Make sure `.env`, `backend/.env`, `frontend/.env`, `.venv/`, `node_modules/`, and `backend/uploads/*` stay ignored (already listed in `.gitignore`).

```powershell
cd "c:\Users\Shiva Shankar\OneDrive\Desktop\Buildwise Ai"
git init
git status
git add .
git commit -m "Prepare BuildWise AI for production deployment"
```

Create an empty private or public repository on GitHub (do **not** initialize with README), then push:

```powershell
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/buildwise-ai.git
git push -u origin main
```

---

## 2. Provision Persistent Cloud Object Storage (Cloudflare R2 or AWS S3)

Render's container filesystem is ephemeral. Configure a private S3-compatible bucket so site photographs persist across deploys and restarts:

1. Create a private bucket named e.g. `buildwise-site-photos` in **Cloudflare R2** (10 GB/month free, zero egress fees) or **AWS S3**.
2. Keep **public bucket access disabled** — BuildWise AI serves images strictly through authenticated FastAPI endpoints (`GET /api/v1/photos/{photo_id}/file`) after verifying project ownership.
3. Generate an API token / Access Key pair with **Object Read & Write** permissions on that bucket:
   - `STORAGE_BACKEND=s3`
   - `S3_BUCKET=buildwise-site-photos`
   - `S3_REGION=auto` (or e.g. `ap-south-1` for AWS S3)
   - `S3_ENDPOINT_URL=https://<ACCOUNT_ID>.r2.cloudflarestorage.com` (leave blank for AWS S3)
   - `S3_ACCESS_KEY_ID=<your-access-key-id>`
   - `S3_SECRET_ACCESS_KEY=<your-secret-access-key>`

---

## 3. Deploy Backend & PostgreSQL on Render

`render.yaml` at the project root pre-configures both `buildwise-ai-api` and `buildwise-ai-db`:

1. Go to **Render Dashboard → New → Blueprint** and connect your GitHub repo.
2. Render detects `render.yaml` and creates:
   - Managed PostgreSQL database `buildwise-ai-db` (`buildwise_ai`)
   - Python Web Service `buildwise-ai-api` (`rootDir: backend`)
     - Build: `pip install -r requirements.txt`
     - Start: `python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - Health check: `/api/v1/health`
3. Set the required secret/non-synced environment variables in Render (**buildwise-ai-api → Environment**):
   - `LLM_API_KEY`: your Gemini API key
   - `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
   - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` (for Forgot Password emails)
   - Temporarily set `FRONTEND_APP_URL` and `BACKEND_CORS_ORIGINS` to `http://localhost:5173`, then update both to your exact Vercel `https://...` URL right after Step 4.
4. Confirm Render deploy succeeds and `https://<your-render-service>.onrender.com/api/v1/health` returns `{"status": "ok", "database": "connected", ...}`.

---

## 4. Deploy Frontend on Vercel

`frontend/vercel.json` is configured with SPA rewrites so direct browser refreshes on routes like `/monitoring`, `/studio`, `/login`, or `/reset-password` never return 404.

1. Go to **Vercel Dashboard → Add New → Project** and import your GitHub repository.
2. Configure:
   - **Framework Preset:** Vite
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api/v1`
4. Click **Deploy** and note your live Vercel URL (e.g. `https://buildwise-ai.vercel.app`).
5. Go back to **Render → buildwise-ai-api → Environment** and update:
   - `FRONTEND_APP_URL` = `https://<your-vercel-domain>.vercel.app`
   - `BACKEND_CORS_ORIGINS` = `https://<your-vercel-domain>.vercel.app`
   Render will automatically redeploy with production CORS and HTTPS reset-password links active.

---

## 5. Optional: Backing Up Local PostgreSQL Data Safely

Your local PostgreSQL 17 database (`localhost:5432/buildwise_ai`) is never modified by deploying to Render. To back up local data before any manual work:

```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -U postgres -d buildwise_ai -F c -f buildwise_local_backup.dump
```

Do not copy local sample data (`GreenVise` sample estimates or test users) into production unless you intentionally want that demo project in production.

---

## 6. Updating After Future Code Changes

1. Make changes locally and verify tests (`pytest -v` in `backend/`) and build (`npm run build` in `frontend/`).
2. Commit and push to GitHub `main`:
   ```powershell
   git add .
   git commit -m "Describe your update"
   git push origin main
   ```
3. Vercel and Render automatically rebuild and redeploy; Render runs `alembic upgrade head` automatically on startup.
