# Architecture & Technology Decisions

## 1. Python 3.11 over Python 3.15
Both Python `3.11.9` and `3.15.3` are installed locally. `backend/.venv` uses Python `3.11.9` because FastAPI, Pydantic, SQLAlchemy, and `psycopg[binary]` provide mature prebuilt Windows wheels.

## 2. SQLAlchemy 2.0 + `psycopg` v3 + Alembic
Uses SQLAlchemy 2.0 with `psycopg[binary]` (v3), auto-normalizing `postgresql://` / `postgres://` URLs to `postgresql+psycopg://` while preserving `sslmode=require`. `pool_pre_ping=True` and `pool_recycle=300` handle Neon's 5-minute scale-to-zero cleanly. All schema changes live in Alembic (`migrations/`) instead of `create_all()`.

## 3. Neon Free Tier (Dev) & Docker Postgres (Containerized)
Uses Neon's permanent free tier (`competitor-snapshot-agent` / `competitor_snapshot`, 1 GB storage/branch, 100 CU-hours/mo, no credit card) for online development. `docker-compose.yml` provides local PostgreSQL 16 with health checks and idempotent seed data.

## 4. Manual Agent Loop (No Agent Framework)
`backend/app/services/agent.py` implements the research loop in plain Python (no LangChain, LangGraph, or CrewAI) using native Gemini/Ollama function calling. Resource limits (`steps=12`, `llm_calls=8`, `searches=6`, `fetches=4`, `tokens=12000`, `time=120s`, `retries=1`) and duplicate query/URL checks are enforced independently in code.

## 5. Free-Tier Gemini Model (`gemini-3.5-flash-lite`) & Ollama Fallback
Live API verification showed Google deprecated `gemini-2.5-flash` for new keys (`404`). Defaulted to `gemini-3.5-flash-lite` (verified with native tool calling and usage metadata). `LLM_PROVIDER=ollama` enables offline local execution if cloud quotas run out. Free-tier/local runs report `$0.000000` estimated cost while still recording real token usage.

## 6. Untrusted Webpage Security (SSRF + Prompt Injection)
`backend/app/services/fetch.py` blocks private/loopback/link-local/metadata/reserved IPs, validates every manual redirect hop, limits download size (`512 KB`) and extracted length (`12,000` chars), strips scripts/comments/hidden nodes, detects plain-text prompt-injection phrases, and wraps external evidence inside `<external_untrusted_webpage>` delimiters separate from `systemInstruction`.

## 7. Programmatic Citation Verification
`backend/app/services/snapshot.py` verifies every URL emitted by the synthesis LLM against the actually retrieved sources list. Hallucinated URLs are stripped and unsupported claims are moved to `research_gaps`. Missing pricing always uses `"No public pricing information found."`.

## 8. Free-Tier Stretch Goals
- **3-Competitor Comparison** reuses the existing `run_research_agent` loop with tighter per-competitor limits (and supports reusing saved snapshots to preserve quota).
- **Monthly Change Detection** uses GitHub Actions (`monthly-monitor.yml`) instead of a paid scheduler, and deterministically separates `newly_discovered` info from actual `pricing_changes`.
