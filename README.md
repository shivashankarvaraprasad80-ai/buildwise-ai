# BuildWise AI — Intelligent Construction Planning & Monitoring Platform

BuildWise AI is a full-stack residential construction planning, cost estimation, material advisory, AI assistant, and project monitoring application built with **React + TypeScript + Tailwind CSS + Recharts** and **Python FastAPI + Pandas + NumPy + SQLAlchemy + Alembic + PostgreSQL**.

---

## Core Modules

1. **Smart House Planning (`/planner`)**
   - Accepts plot dimensions, floor count, bedrooms, bathrooms, kitchens, living areas, and orientation.
   - Generates floor-by-floor space allocations, proportional setbacks, room dimensions, and an interactive 2D SVG schematic.
   - Explicitly labeled as a **preliminary concept** requiring licensed architectural and structural engineering review.
2. **Construction Cost Estimator (`/estimator`)**
   - Calculates core quantities (cement bags, TMT steel, sand, aggregate, bricks) using Pandas & NumPy.
   - Provides editable regional unit-price baselines (no fabricated live vendor feeds), labour charges, and additional expenses (design, permits, MEP, contingency).
   - Exports downloadable PDF estimation reports via ReportLab.
3. **Material Recommendation System (`/materials`)**
   - Multi-criteria material recommendations by budget tier (`basic`, `standard`, `premium`), climate zone, and priority (`durability`, `cost`, `eco`).
   - Displays estimated quantities, advantages, disadvantages, suitability scores, and a side-by-side comparison matrix.
4. **BuildWise AI Assistant (`/assistant`)**
   - Backend-proxied conversational assistant (`gemini`, `openai`, or `openai_compatible` configured via `.env`).
   - Injects active project context (area, quality tier, budget, expenses, stage progress) and persists chat sessions in `chat_history`.
5. **Construction Monitoring (`/monitoring`)**
   - Tracks construction stages, tasks, milestone deadlines, expenses, progress logs, and user-uploaded site photographs.
   - Generates Recharts stage completion visualizations and downloadable PDF progress reports.

---

## Project Structure

```text
Buildwise Ai/
├── .env.example
├── docker-compose.yml
├── ARCHITECTURE.md
├── docs/
│   └── deployment.md
├── backend/
│   ├── alembic/                 # PostgreSQL schema migrations
│   ├── app/
│   │   ├── api/v1/              # FastAPI endpoints (Auth, Dashboard, Modules 1-5)
│   │   ├── core/                # Config, JWT security, exception handlers
│   │   ├── db/                  # SQLAlchemy base & session management
│   │   ├── models/              # 11 relational ORM models
│   │   ├── schemas/             # Pydantic v2 validation schemas
│   │   └── services/            # Planning, Cost, Material, Monitoring, PDF & AI services
│   └── tests/                   # Pytest integration & engine tests
└── frontend/
    └── src/
        ├── api/                 # Typed REST client
        ├── components/          # Layout shell, UI primitives, 2D FloorPlanCanvas
        ├── context/             # JWT AuthContext
        └── pages/               # Dashboard + Modules 1-5 pages
```

---

## Local Setup

### 1. Configure Environment Variables
Copy `.env.example` to `.env` in the repository root and update `DATABASE_URL`, `JWT_SECRET_KEY`, and `LLM_API_KEY`:

```powershell
Copy-Item .env.example .env
```

### 2. Backend Setup (FastAPI + PostgreSQL + Alembic)
Ensure PostgreSQL is running and create the database (e.g. `buildwise_ai`):

```sql
CREATE DATABASE buildwise_ai;
```

Activate the backend virtual environment, run Alembic migrations, and start Uvicorn:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API documentation will be available at `http://localhost:8000/docs`.

### 3. Frontend Setup (React + Vite + Tailwind CSS)
Requires Node.js 20+ LTS:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
