from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.comparison import router as comparison_router
from app.api.monitored import router as monitored_router
from app.api.runs import router as runs_router
from app.api.snapshots import router as snapshots_router
from app.core.config import settings

app = FastAPI(
    title="Competitor Snapshot Agent API",
    description="Backend API for source-backed competitor intelligence research.",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(runs_router)
app.include_router(snapshots_router)
app.include_router(comparison_router)
app.include_router(monitored_router)


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Friendly landing endpoint for browser visits to the API base URL."""
    return {
        "service": "Competitor Snapshot Agent API",
        "status": "ok",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["health"])
def health_check() -> dict[str, object]:
    """Basic liveness check that does not expose secrets or mutate the database."""
    return {
        "status": "ok",
        "service": "competitor-snapshot-agent",
        "llm_provider": settings.llm_provider,
        "database_configured": bool(settings.database_url.strip()),
    }
