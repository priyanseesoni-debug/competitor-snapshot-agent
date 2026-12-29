# Competitor Snapshot Agent

An AI-powered competitor research assistant that accepts a company name or website, runs a manually implemented, resource-bounded research agent using web search and SSRF-safe webpage fetching, and generates a source-backed one-page competitor intelligence snapshot.

> Built as **Project #13** for AI Adoption Specialist training at E2M, using strictly free-tier services and local-first development.

## Status — All 8 Phases Complete

- [x] **Phase 1:** Repository scaffold, Python 3.11 venv, SQLAlchemy ORM models, config
- [x] **Phase 2:** Neon PostgreSQL verified, Alembic migrations (`runs`, `steps`, `snapshots`, `monitored_companies`), FastAPI CRUD API & SSE streaming
- [x] **Phase 3:** SSRF-safe webpage fetcher (`fetch.py`) & Tavily free-tier search (`search.py`)
- [x] **Phase 4:** Manual tool-calling agent loop (`agent.py`), hard resource limits, Gemini (`gemini-3.5-flash-lite`) & Ollama adapters (`llm.py`), FastAPI background execution (`runner.py`)
- [x] **Phase 5:** Company disambiguation (`identify.py`), citation-verified snapshot synthesis (`snapshot.py`), evidence statuses, `select-company` & `rerun` endpoints
- [x] **Phase 6:** Next.js + TypeScript + Tailwind CSS frontend (Dashboard, Live Research + Disambiguation, Snapshot Details)
- [x] **Phase 7 (Stretch Goals):** 3-competitor comparison (`/compare/[snapshotId]`) & monthly change detection (`/changes` + GitHub Actions workflow)
- [x] **Phase 8:** GitHub Actions CI (`ci.yml`), idempotent seed data (`seed/seed_data.py`), Dockerfiles & `docker-compose.yml`, and 13-scenario automated test suite

## Tech Stack (Free-Tier Only)

- **Frontend:** Next.js 15, TypeScript, Tailwind CSS
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2.0, `psycopg` v3, Alembic
- **Database:** PostgreSQL on [Neon](https://neon.tech) free tier (or local Postgres via Docker Compose)
- **AI:** Google Gemini API (`gemini-3.5-flash-lite`, configurable free tier) + optional local Ollama fallback
- **Web Research:** Tavily free tier (1,000 credits/month), Python `requests`, `beautifulsoup4`
- **Live Updates:** Server-Sent Events (SSE)
- **Automation & CI:** GitHub Actions (`ci.yml` + `monthly-monitor.yml`)
- **Containerization:** Docker & Docker Compose

## Local Development (Windows PowerShell — No Docker Required)

> **Windows note:** Call `.venv\Scripts\python.exe` and `npm.cmd` directly to avoid Microsoft Store Python stubs and PowerShell execution-policy blocks.

### 1. Backend Environment
```powershell
& "C:\Users\Priyansee Soni\AppData\Local\Python\pythoncore-3.11-64\python.exe" -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 2. Configure `backend\.env` (Never Commit)
Set your free-tier keys in `backend\.env` (see `.env.example` for all options):
- `DATABASE_URL=` (Neon PostgreSQL connection string)
- `GEMINI_API_KEY=` (Google AI Studio free tier)
- `GEMINI_MODEL=gemini-3.5-flash-lite`
- `TAVILY_API_KEY=` (Tavily free tier)

### 3. Verify DB & Run Migrations
```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\test_db_connection.py
.\backend\.venv\Scripts\python.exe -m alembic upgrade head
```

### 4. Start Backend & Frontend
Terminal 1 (Backend):
```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend
```
Terminal 2 (Frontend):
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open **`http://localhost:3000`** (API Swagger docs: **`http://127.0.0.1:8000/docs`**).

## Running With Docker Compose

Starts PostgreSQL 16, runs Alembic migrations + idempotent demo seed data (`ExampleDemo (Linear)` baseline & current snapshots), starts FastAPI, and serves Next.js on port `3000`:

```powershell
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/docs`
- Note: Pass `GEMINI_API_KEY` and `TAVILY_API_KEY` via a root `.env` file to run live web research inside Docker. Even without API keys, seeded demo snapshots and change detection work offline.

## Tests (13-Scenario Coverage)

```powershell
.\backend\.venv\Scripts\python.exe -m pytest -v
```
Frontend build check:
```powershell
cd frontend
npm.cmd run build
```

## Monthly Monitoring (Free Tier — GitHub Actions)

Add these repository secrets in GitHub (`Settings -> Secrets and variables -> Actions`):
- `DATABASE_URL`
- `GEMINI_API_KEY`
- `TAVILY_API_KEY`

`.github/workflows/monthly-monitor.yml` runs on the 1st of every month (`0 6 1 * *`) and can also be triggered manually via **workflow_dispatch**.
