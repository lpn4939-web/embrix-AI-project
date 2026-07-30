"""Typed application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """All runtime choices live here so adapters can be swapped without code changes."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="EMBRIX_",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg2://postgres:password@localhost:5432/embrix_db"
    database_statement_timeout_ms: int = 30_000

    llm_provider: Literal["ollama"] = "ollama"
    llm_model: str = "qwen3.5"
    llm_base_url: str = "http://localhost:11434"
    llm_timeout_seconds: int = 60

    embedding_provider: Literal["ollama"] = "ollama"
    embedding_model: str = "nomic-embed-text"
    embedding_base_url: str = "http://localhost:11434"
    embedding_timeout_seconds: int = 30

    vector_provider: Literal["chroma", "memory"] = "chroma"
    vector_collection: str = "schema_metadata"
    vector_path: Path = Field(default=PROJECT_ROOT / "chroma_db")

    snapshot_path: Path = Field(default=PROJECT_ROOT / "schema_snapshot.json")
    validation_log_path: Path = Field(default=PROJECT_ROOT / "validation_failures.log")

    retrieval_top_k: int = 5
    retrieval_expand_foreign_keys: bool = True
    query_max_retries: int = 2
    query_default_limit: int = 50
    query_max_rows: int = 500

    introspection_include_counts: bool = False
    introspection_sample_rows: int = 0


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    """Useful for tests and embedding this package in other applications."""
    get_settings.cache_clear()

