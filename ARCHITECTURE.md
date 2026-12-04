# BuildWise AI — Project Architecture (Initial Draft)

> **Status:** Initial architecture outline created before application scaffolding.
> **Workspace Verified:** `c:\Users\Shiva Shankar\OneDrive\Desktop\Buildwise Ai` (accessible; currently contains only `.vscode/settings.json`).

---

## 1. Purpose

This document outlines a simple, modular starting architecture for **BuildWise AI** to review and confirm before generating the application codebase.

---

## 2. Proposed System Overview

```text
+-------------------+        HTTP / JSON        +------------------------+
|   Web Frontend    | <-----------------------> |    Backend API         |
|  (UI / Dashboard) |                           |  (Routes / Validation) |
+-------------------+                           +-----------+------------+
                                                            |
                                           +----------------+----------------+
                                           |                                 |
                                           v                                 v
                                +---------------------+           +---------------------+
                                |  AI / Agent Layer   |           |   Data & Storage    |
                                | (Prompts / Workflows|           | (DB / File Assets)  |
                                |  / Model Adapters)  |           |                     |
                                +---------------------+           +---------------------+
```

---

## 3. Core Layers & Responsibilities

| Layer | Responsibility | Suggested Directory |
| --- | --- | --- |
| **Frontend (UI)** | User workflows, forms, project views, and API integration | `frontend/` or `src/app/` |
| **Backend (API)** | Request handling, auth/validation, and business logic orchestration | `backend/` or `src/server/` |
| **AI Service Layer** | LLM provider abstraction, prompt templates, and structured output parsing | `backend/ai/` or `src/ai/` |
| **Data & Persistence** | Domain models, migrations, and file/document storage | `backend/db/` or `prisma/` |
| **Configuration & Docs** | Environment templates, scripts, and architectural notes | `.env.example`, `docs/` |

---

## 4. Proposed Repository Layout (Pre-Scaffolding)

```text
Buildwise Ai/
├── .vscode/
│   └── settings.json        # Existing workspace configuration (unchanged)
├── ARCHITECTURE.md          # This architecture document
├── frontend/                # (Planned) Client application
├── backend/                 # (Planned) API server & AI orchestration
├── .env.example             # (Planned) Environment variable template
└── README.md                # (Planned) Setup & run instructions
```

---

## 5. Open Decisions Before Code Generation

Before generating the application, confirm:
1. **Domain Scope:** Primary BuildWise AI features (e.g., construction/project estimation, AI builder assistant, cost planning, or workflow automation).
2. **Tech Stack:** Preferred frontend (e.g., Next.js / React + Vite) and backend (e.g., Node.js/TypeScript or Python/FastAPI).
3. **Persistence & Auth:** Database choice (e.g., SQLite for local dev vs. PostgreSQL) and whether authentication is needed in v1.
4. **AI Provider:** Target model/API provider and required environment variables.
