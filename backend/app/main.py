from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

app = FastAPI(
    title="Competitor Snapshot Agent API",
    description="Backend API for source-backed competitor intelligence research.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["health"])
def health_check() -> dict[str, object]:
    """Basic liveness check that does not expose secrets or mutate the database."""
    return {
        "status": "ok",
        "service": "competitor-snapshot-agent",
        "llm_provider": settings.llm_provider,
        "database_configured": bool(settings.database_url.strip()),
    }
