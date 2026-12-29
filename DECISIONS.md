# Architecture & Technology Decisions

This document records the key technical choices for **Competitor Snapshot Agent** and why each was made.

## 1. Python 3.11 over Python 3.15
- **Context:** Both Python `3.11.9` and `3.15.3` are installed locally.
- **Decision:** Use Python `3.11.9` for `backend/.venv`.
- **Reason:** Python `3.11` has mature prebuilt binary wheels on Windows for FastAPI, Pydantic, SQLAlchemy, and `psycopg[binary]`, avoiding C-compiler errors and version incompatibilities.

## 2. SQLAlchemy 2.0 + `psycopg` v3 for PostgreSQL
- **Context:** Connecting FastAPI to Neon's online PostgreSQL database (and later Docker Postgres).
- **Decision:** Use SQLAlchemy 2.0 with the `psycopg[binary]` (v3) driver and normalize `postgresql://` / `postgres://` URLs to `postgresql+psycopg://` at runtime.
- **Reason:** `psycopg` v3 is the modern maintained PostgreSQL driver with strong Windows wheel support, native TLS/SSL (`sslmode=require`), and clean SQLAlchemy 2.0 compatibility. `pool_pre_ping=True` and `pool_recycle=300` handle Neon's 5-minute scale-to-zero behavior gracefully.

## 3. Neon Free Tier for Development Database
- **Context:** Strict \$0 budget, no credit card, and no local PostgreSQL server installed.
- **Decision:** Use Neon's free tier (project `competitor-snapshot-agent`, database `competitor_snapshot`) during development, and add local PostgreSQL via Docker Compose in the final infrastructure stage.
- **Reason:** Permanent free tier (1 GB storage per branch, 100 CU-hours/month, no credit card). Easy migration path via standard `DATABASE_URL` and Alembic.

## 4. Schema Design (No Auto-Creation in Production)
- **Context:** Four core tables: `runs`, `steps`, `snapshots`, `monitored_companies`.
- **Decision:** Define SQLAlchemy ORM models first, verify the live database connection read-only, then manage all schema changes via Alembic migrations instead of calling `Base.metadata.create_all()`.
- **Reason:** Keeps schema history auditable, repeatable, and safe across dev/staging/prod environments.

## 5. Manual Agent Loop (No Agent Framework)
- **Context:** Mentor requirement to understand and control agent behavior directly.
- **Decision:** Implement the research loop in plain Python (`backend/app/services/agent.py`) without LangChain, LangGraph, or CrewAI.
- **Reason:** Full transparency over tool calling, retry handling, prompt-injection boundaries, token accounting, and hard resource limits.
