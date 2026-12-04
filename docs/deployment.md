# BuildWise AI — Production Deployment Guide

## 1. Environment Checklist

Configure a strong `.env` file (never commit `.env` to Git):

| Variable | Production Guidance |
| --- | --- |
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `DATABASE_URL` | `postgresql+psycopg://<user>:<strong_password>@<host>:5432/buildwise_ai` |
| `JWT_SECRET_KEY` | Cryptographically random 64+ character secret |
| `BACKEND_CORS_ORIGINS` | Exact production frontend origin(s), e.g. `https://app.buildwise.example.com` |
| `LLM_PROVIDER` | `gemini`, `openai`, or `openai_compatible` |
| `LLM_API_KEY` | Secret API key kept strictly on the backend |
| `UPLOAD_DIR` | Persistent volume path for uploaded site photographs |

---

## 2. Database Migrations

Always apply schema migrations before starting the API server:

```bash
cd backend
alembic upgrade head
```

---

## 3. Containerized Deployment (Docker Compose)

1. Build and start PostgreSQL + FastAPI backend:
   ```bash
   docker compose up -d --build
   ```
2. Run migrations inside the backend container:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
3. Build the frontend static bundle (`frontend/dist`) and serve behind Nginx/Caddy with TLS (`https://`), proxying `/api/*` to `http://127.0.0.1:8000`.

---

## 4. Security & Operational Hardening

- Terminate HTTPS at your reverse proxy (Nginx, Caddy, or cloud load balancer).
- Back up PostgreSQL daily (`pg_dump`) and snapshot the `backend/uploads` volume.
- Restrict upload permissions and enforce `MAX_UPLOAD_SIZE_MB` at both Nginx (`client_max_body_size`) and FastAPI.
- Rotate `JWT_SECRET_KEY` and `LLM_API_KEY` periodically.
