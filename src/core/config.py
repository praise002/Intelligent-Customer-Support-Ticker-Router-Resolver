from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ticket_router"
    REDIS_URL: str = "redis://localhost:6379/0"
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5500", "http://localhost:5500"]

    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_MODEL: str = "openai/gpt-4o-mini"
    # Comma separated. OpenRouter tries these in order if the primary model fails.
    LLM_FALLBACK_MODELS: str = "anthropic/claude-haiku-4.5,google/gemini-2.5-flash-lite"
    EMBEDDING_MODEL: str = "openai/text-embedding-3-small"
    RERANK_MODEL: str = "cohere/rerank-v3.5"
    LLM_TIMEOUT_SECONDS: float = 30
    RERANK_TIMEOUT_SECONDS: float = 15

    CHROMA_DIR: str = "data/chroma"
    KB_PATH: str = "data/kb/tidepay-faq.md"
    RAG_CANDIDATES: int = 10
    # One extra, cheap model call turns the ticket into a search question before retrieval.
    QUERY_REWRITE_ENABLED: bool = True
    LLM_REWRITE_MODEL: str = "google/gemini-2.5-flash-lite"
    # A second, model-based input check for tickets the pattern rules let through.
    MODEL_GUARDRAIL_ENABLED: bool = True
    LLM_GUARDRAIL_MODEL: str = "google/gemini-2.5-flash-lite"
    RAG_SOURCES_SHOWN: int = 3
    # Calibrated with scripts/calibrate.py. Rerank scores:
    RAG_CONFIDENCE_THRESHOLD: float = 0.5
    RAG_ANSWER_FLOOR: float = 0.10
    # Used only when rerank did not run (cosine similarity):
    RAG_COSINE_MIN_SCORE: float = 0.35

    @property
    def llm_fallback_models(self) -> list[str]:
        return [m.strip() for m in self.LLM_FALLBACK_MODELS.split(",") if m.strip()]


settings = Settings()
