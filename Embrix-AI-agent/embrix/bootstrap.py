"""Composition root: the only module that selects concrete providers."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from embrix.adapters.database import PostgresDatabase
from embrix.adapters.embeddings import OllamaEmbedder
from embrix.adapters.llm import OllamaSQLGenerator
from embrix.adapters.schema import JsonSchemaRepository
from embrix.adapters.vector import ChromaVectorIndex, MemoryVectorIndex
from embrix.config import Settings, get_settings
from embrix.ports.database import Database
from embrix.ports.embeddings import Embedder
from embrix.ports.llm import SQLGenerator
from embrix.ports.schema_repository import SchemaRepository
from embrix.ports.vector_index import VectorIndex
from embrix.services.audit import JsonlAuditLogger
from embrix.services.nl2sql import NL2SQLService
from embrix.services.retrieval import SchemaRetrievalService
from embrix.services.schema_sync import SchemaSyncService


@dataclass(slots=True)
class Container:
    settings: Settings
    database: Database
    repository: SchemaRepository
    embedder: Embedder
    vector_index: VectorIndex
    generator: SQLGenerator
    retrieval: SchemaRetrievalService
    schema_sync: SchemaSyncService
    nl2sql: NL2SQLService


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or get_settings()
    database = PostgresDatabase(
        settings.database_url,
        statement_timeout_ms=settings.database_statement_timeout_ms,
    )
    repository = JsonSchemaRepository(settings.snapshot_path)
    embedder = OllamaEmbedder(
        model=settings.embedding_model,
        base_url=settings.embedding_base_url,
        timeout_seconds=settings.embedding_timeout_seconds,
    )
    if settings.vector_provider == "memory":
        vector_index: VectorIndex = MemoryVectorIndex()
    else:
        vector_index = ChromaVectorIndex(
            settings.vector_path,
            settings.vector_collection,
        )
    generator = OllamaSQLGenerator(
        model=settings.llm_model,
        base_url=settings.llm_base_url,
        timeout_seconds=settings.llm_timeout_seconds,
        default_limit=settings.query_default_limit,
    )
    retrieval = SchemaRetrievalService(repository, embedder, vector_index)
    schema_sync = SchemaSyncService(
        database,
        repository,
        retrieval,
        include_counts=settings.introspection_include_counts,
        sample_rows=settings.introspection_sample_rows,
    )
    nl2sql = NL2SQLService(
        retrieval,
        generator,
        database,
        JsonlAuditLogger(settings.validation_log_path),
        default_top_k=settings.retrieval_top_k,
        expand_foreign_keys=settings.retrieval_expand_foreign_keys,
        max_retries=settings.query_max_retries,
        max_rows=settings.query_max_rows,
    )
    return Container(
        settings=settings,
        database=database,
        repository=repository,
        embedder=embedder,
        vector_index=vector_index,
        generator=generator,
        retrieval=retrieval,
        schema_sync=schema_sync,
        nl2sql=nl2sql,
    )


@lru_cache
def get_container() -> Container:
    return build_container()

