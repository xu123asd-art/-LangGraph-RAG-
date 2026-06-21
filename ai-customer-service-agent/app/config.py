from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """项目配置：统一管理环境变量、模型参数和本地路径。"""

    app_name: str = Field(
        default="AI Customer Service Agent",
        validation_alias=AliasChoices("APP_NAME"),
    )
    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENVIRONMENT"),
    )
    debug: bool = Field(
        default=True,
        validation_alias=AliasChoices("APP_DEBUG"),
    )

    openai_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("OPENAI_API_KEY", "APP_OPENAI_API_KEY"),
    )
    openai_base_url: str = Field(
        default="",
        validation_alias=AliasChoices("OPENAI_BASE_URL", "APP_OPENAI_BASE_URL"),
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("LLM_MODEL", "APP_LLM_MODEL"),
    )
    llm_temperature: float = Field(
        default=0.2,
        validation_alias=AliasChoices("LLM_TEMPERATURE", "APP_LLM_TEMPERATURE"),
    )

    embedding_model: str = Field(
        default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        validation_alias=AliasChoices("EMBEDDING_MODEL", "APP_EMBEDDING_MODEL"),
    )

    knowledge_base_path: Path = Field(
        default=PROJECT_ROOT / "data" / "knowledge_base.txt",
        validation_alias=AliasChoices("KNOWLEDGE_BASE_PATH", "APP_KNOWLEDGE_BASE_PATH"),
    )
    vector_store_path: Path = Field(
        default=PROJECT_ROOT / "storage" / "faiss_index",
        validation_alias=AliasChoices("VECTOR_STORE_PATH", "APP_VECTOR_STORE_PATH"),
    )
    static_dir: Path = Field(
        default=PROJECT_ROOT / "static",
        validation_alias=AliasChoices("STATIC_DIR", "APP_STATIC_DIR"),
    )
    top_k: int = Field(
        default=3,
        validation_alias=AliasChoices("TOP_K", "APP_TOP_K"),
    )

    api_timeout_seconds: int = Field(
        default=60,
        validation_alias=AliasChoices("API_TIMEOUT_SECONDS", "APP_API_TIMEOUT_SECONDS"),
    )

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_prefix="APP_",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    database_url: str = Field(
    default="",
    validation_alias=AliasChoices("DATABASE_URL", "APP_DATABASE_URL"),
    )

    # ── Multi-turn conversation ──────────────────────────────────────────
    conversation_history_turns: int = Field(
        default=5,
        validation_alias=AliasChoices("CONVERSATION_HISTORY_TURNS", "APP_CONVERSATION_HISTORY_TURNS"),
    )
    conversation_history_max_chars: int = Field(
        default=2000,
        validation_alias=AliasChoices("CONVERSATION_HISTORY_MAX_CHARS", "APP_CONVERSATION_HISTORY_MAX_CHARS"),
    )

    # ── Streaming (SSE) ──────────────────────────────────────────────────
    streaming_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("STREAMING_ENABLED", "APP_STREAMING_ENABLED"),
    )
    streaming_delay_ms: int = Field(
        default=30,
        validation_alias=AliasChoices("STREAMING_DELAY_MS", "APP_STREAMING_DELAY_MS"),
    )

    # ── RAG enhancement ──────────────────────────────────────────────────
    query_rewriting_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("QUERY_REWRITING_ENABLED", "APP_QUERY_REWRITING_ENABLED"),
    )
    hybrid_search_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("HYBRID_SEARCH_ENABLED", "APP_HYBRID_SEARCH_ENABLED"),
    )
    hybrid_search_bm25_weight: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        validation_alias=AliasChoices("HYBRID_SEARCH_BM25_WEIGHT", "APP_HYBRID_SEARCH_BM25_WEIGHT"),
    )
    reranking_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("RERANKING_ENABLED", "APP_RERANKING_ENABLED"),
    )
    reranker_model: str = Field(
        default="cross-encoder/ms-marco-MiniLM-L-6-v2",
        validation_alias=AliasChoices("RERANKER_MODEL", "APP_RERANKER_MODEL"),
    )
    reranker_top_k: int = Field(
        default=3,
        validation_alias=AliasChoices("RERANKER_TOP_K", "APP_RERANKER_TOP_K"),
    )

    # ── Agent (LangGraph) ────────────────────────────────────────────────
    graph_agent_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("GRAPH_AGENT_ENABLED", "APP_GRAPH_AGENT_ENABLED"),
    )
    llm_agent_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("LLM_AGENT_ENABLED", "APP_LLM_AGENT_ENABLED"),
    )
    agent_max_iterations: int = Field(
        default=3,
        validation_alias=AliasChoices("AGENT_MAX_ITERATIONS", "APP_AGENT_MAX_ITERATIONS"),
    )

    # ── FAQ cache ────────────────────────────────────────────────────────
    faq_cache_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("FAQ_CACHE_ENABLED", "APP_FAQ_CACHE_ENABLED"),
    )
    faq_cache_max_size: int = Field(
        default=1000,
        validation_alias=AliasChoices("FAQ_CACHE_MAX_SIZE", "APP_FAQ_CACHE_MAX_SIZE"),
    )

    # ── Rate limiting ────────────────────────────────────────────────────
    rate_limit_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("RATE_LIMIT_ENABLED", "APP_RATE_LIMIT_ENABLED"),
    )
    rate_limit_requests_per_minute: int = Field(
        default=60,
        validation_alias=AliasChoices("RATE_LIMIT_REQUESTS_PER_MINUTE", "APP_RATE_LIMIT_REQUESTS_PER_MINUTE"),
    )
    rate_limit_burst_size: int = Field(
        default=10,
        validation_alias=AliasChoices("RATE_LIMIT_BURST_SIZE", "APP_RATE_LIMIT_BURST_SIZE"),
    )
    trust_proxy_headers: bool = Field(
        default=False,
        validation_alias=AliasChoices("TRUST_PROXY_HEADERS", "APP_TRUST_PROXY_HEADERS"),
    )

    @field_validator("knowledge_base_path", "vector_store_path", "static_dir", mode="before")
    @classmethod
    def resolve_project_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if path.is_absolute():
            return path
        return PROJECT_ROOT / path

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
