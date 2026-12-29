from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from backend/.env and environment variables."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = ""

    # LLM configuration
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    # Web search
    tavily_api_key: str = ""

    # Agent hard limits (enforced independently of the LLM)
    max_agent_steps: int = 12
    max_llm_calls: int = 8
    max_search_requests: int = 6
    max_webpage_fetches: int = 4
    max_cumulative_tokens: int = 24000
    synthesis_reserved_tokens: int = 5000
    max_execution_seconds: int = 120
    max_tool_retries: int = 1

    # Secure webpage fetching limits
    fetch_timeout_seconds: int = 10
    max_download_bytes: int = 512000
    max_extracted_chars: int = 12000

    # CORS
    backend_cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.backend_cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
