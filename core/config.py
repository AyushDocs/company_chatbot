from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ─── OpenAI ────────────────────────────────
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_cheap_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-large"

    # ─── HuggingFace ───────────────────────────
    hf_embedding_model: str = "BAAI/bge-m3"
    hf_reranker_model: str = "BAAI/bge-reranker-v2-m3"
    hf_compact_model: str = "microsoft/Phi-3-mini-4k-instruct"
    hf_jailbreak_model: str = "ProtectAI/deberta-v3-base-prompt-injection-v2"

    # ─── Qdrant ────────────────────────────────
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: str = ""
    qdrant_collection: str = "company_docs"

    # ─── Redis ─────────────────────────────────
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""

    # ─── Auth ──────────────────────────────────
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    keycloak_url: str = ""
    keycloak_realm: str = ""
    keycloak_client_id: str = ""

    # ─── Blockchain ────────────────────────────
    eth_rpc_url: str = "http://localhost:8545"
    audit_contract_address: str = ""
    ethereum_private_key: str = ""

    # ─── Database ──────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./data/chatbot.db"

    # ─── Retrieval ─────────────────────────────
    top_k_initial: int = 50
    top_k_rerank: int = 10
    top_k_final: int = 5
    rrf_k: int = 60
    hyde_enabled: bool = True
    cache_enabled: bool = True
    cache_ttl_seconds: int = 3600

    # ─── Security ──────────────────────────────
    jailbreak_rule_enabled: bool = True
    jailbreak_model_enabled: bool = True
    behavioral_enabled: bool = True
    output_validation_enabled: bool = True
    jailbreak_threshold: float = 0.7
    secondary_judge_enabled: bool = True

    # ─── Budget ────────────────────────────────
    budget_enabled: bool = True
    budget_daily_level0: float = 0.0
    budget_daily_level1: float = 10.0
    budget_daily_level2: float = 50.0
    budget_daily_level3: float = 200.0
    budget_daily_level4: float = 500.0

    # ─── Observability ─────────────────────────
    otel_service_name: str = "company-chatbot"
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"

    # ─── Document Lifecycle ────────────────────
    doc_stale_days: int = 90
    doc_archive_days: int = 120

    # ─── History ───────────────────────────────
    history_max_turns: int = 10
    history_compact_after: int = 6

    # ─── Paths ─────────────────────────────────
    data_dir: str = "data"
    archive_dir: str = "data/archive"

    # ─── Alerting ──────────────────────────────
    slack_webhook_url: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_tls: bool = True
    smtp_from: str = "alerts@company-chatbot.local"
    smtp_user: str = ""
    smtp_password: str = ""
    alert_recipients: str = "admin@company.local"


settings = Settings()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / settings.data_dir
ARCHIVE_DIR = BASE_DIR / settings.archive_dir
