# Competitor Snapshot Agent

An AI-powered competitor research assistant that takes a company name or website, runs a manually implemented, resource-bounded research agent using web search and safe webpage fetching, and produces a source-backed one-page competitor intelligence snapshot.

> Built as **Project #13** for AI Adoption Specialist training at E2M, using strictly free-tier services and local-first development.

## Status

**Phase 7 — Stretch Goals (Comparison & Monthly Change Detection)** (complete)
- [x] Repository structure and Git setup
- [x] Backend configuration, SQLAlchemy models, and Neon connection test script
- [x] Neon PostgreSQL connection verified
- [x] Alembic migrations & initial tables (`runs`, `steps`, `snapshots`, `monitored_companies`)
- [x] Backend CRUD API & SSE streaming (`POST/GET /api/runs`, `/steps`, `/stream`, `/select-company`, `/rerun`, `/api/snapshots/{id}`, `/api/monitored-companies`)
- [x] Secure webpage fetcher (`backend/app/services/fetch.py`) & Tavily search service (`backend/app/services/search.py`)
- [x] Manual tool-calling agent loop (`backend/app/services/agent.py`), Gemini/Ollama adapters (`backend/app/services/llm.py`), hard resource limits & FastAPI background runner (`backend/app/services/runner.py`)
- [x] Company disambiguation (`backend/app/services/identify.py`), citation-verified snapshot synthesis (`backend/app/services/snapshot.py`) & evidence statuses
- [x] Next.js frontend (Dashboard, Live Research + Disambiguation, Snapshot Details)
- [x] Stretch goals: 3-competitor comparison (`/compare/[snapshotId]`) & monthly change detection (`/changes` + GitHub Actions workflow)
- [ ] Test suite (13 scenarios), CI workflow, seed data, and Docker Compose

## Tech Stack (Free-Tier Only)

- **Frontend:** Next.js, TypeScript, Tailwind CSS
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, `psycopg` v3, Alembic
- **Database:** PostgreSQL on [Neon](https://neon.tech) free tier (Docker Postgres added in final stage)
- **AI:** Google Gemini API (Google AI Studio free tier), configurable, with optional local Ollama fallback
- **Web Research:** Tavily free tier, Python `requests`, `beautifulsoup4`
- **Live Updates:** Server-Sent Events (SSE)

## Local Setup (Windows PowerShell)

> **Windows note:** This environment has both Python `3.11` and `3.15`, and PowerShell's execution policy may block `Activate.ps1` and `npm.ps1`. Calling `.venv\Scripts\python.exe` and `npm.cmd` directly avoids those issues.

### 1. Backend Environment
```powershell
& "C:\Users\Priyansee Soni\AppData\Local\Python\pythoncore-3.11-64\python.exe" -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 2. Configure Environment Variables
Copy values into `backend\.env` (never commit `backend\.env`):
- Paste your Neon PostgreSQL connection string into `DATABASE_URL=`

### 3. Verify Neon Database Connection (Read-Only)
This checks connectivity without creating or modifying any tables:
```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_db_connection.py
```

### 4. Run the Backend API
```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```
Then open `http://127.0.0.1:8000/api/health`.

### 5. Run the Frontend (Next.js)
In a second PowerShell terminal:
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:3000`.

### 6. Run Tests
```powershell
.\backend\.venv\Scripts\python.exe -m pytest
```
