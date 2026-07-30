"""Embrix HTTP application."""

from __future__ import annotations

from dataclasses import asdict

from fastapi import Depends, FastAPI, HTTPException, status

from embrix.api.models import (
    AskRequest,
    AskResponse,
    QuestionRequest,
    SchemaSyncRequest,
    ValidateRequest,
    ValidationResponse,
)
from embrix.bootstrap import Container, get_container


def create_app() -> FastAPI:
    app = FastAPI(
        title="Embrix AI Agent API",
        version="0.2.0",
        description="Schema-aware retrieval, validation, and NL-to-SQL services.",
    )

    @app.get("/v1/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/ready", tags=["system"])
    def readiness(container: Container = Depends(get_container)) -> dict:
        checks = {
            "snapshot": container.repository.exists(),
            "database": container.database.healthcheck(),
            "llm": container.generator.healthcheck(),
            "embeddings": container.embedder.healthcheck(),
            "vector_index": container.vector_index.healthcheck(),
        }
        ready = all(checks.values())
        return {"ready": ready, "checks": checks}

    @app.get("/v1/schema", tags=["schema"])
    def schema_status(container: Container = Depends(get_container)) -> dict:
        if not container.repository.exists():
            raise HTTPException(status_code=404, detail="Schema snapshot does not exist.")
        snapshot = container.repository.load()
        return {
            "version_hash": snapshot.version_hash,
            "last_synced_at": snapshot.last_synced_at,
            "table_count": len(snapshot.tables),
            "schemas": sorted({table.schema_name for table in snapshot.tables.values()}),
        }

    @app.post("/v1/schema/sync", tags=["schema"])
    def sync_schema(
        request: SchemaSyncRequest,
        container: Container = Depends(get_container),
    ) -> dict:
        try:
            return asdict(
                container.schema_sync.sync(
                    target_schemas=request.schemas,
                    force_reindex=request.force_reindex,
                )
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/v1/schema/index", tags=["schema"])
    def rebuild_index(container: Container = Depends(get_container)) -> dict:
        try:
            return container.retrieval.sync_index(force=True)
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/v1/retrieval", tags=["query"])
    def retrieve(
        request: QuestionRequest,
        container: Container = Depends(get_container),
    ) -> dict:
        try:
            result = container.retrieval.retrieve(
                request.question,
                top_k=request.top_k or container.settings.retrieval_top_k,
                expand_foreign_keys=container.settings.retrieval_expand_foreign_keys,
            )
            return {
                "tables": [
                    {
                        "qualified_name": table.qualified_name,
                        "description": table.description,
                        "score": result.scores.get(table.qualified_name),
                    }
                    for table in result.tables
                ]
            }
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/v1/query/generate", tags=["query"])
    def generate(
        request: QuestionRequest,
        container: Container = Depends(get_container),
    ) -> dict:
        try:
            sql, tables = container.nl2sql.generate(request.question, request.top_k)
            return {"sql": sql, "retrieved_tables": tables}
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/v1/query/validate", response_model=ValidationResponse, tags=["query"])
    def validate(
        request: ValidateRequest,
        container: Container = Depends(get_container),
    ) -> ValidationResponse:
        return ValidationResponse(**asdict(container.database.validate(request.sql)))

    @app.post("/v1/query/ask", response_model=AskResponse, tags=["query"])
    def ask(
        request: AskRequest,
        container: Container = Depends(get_container),
    ) -> AskResponse:
        try:
            result = container.nl2sql.ask(
                request.question,
                top_k=request.top_k,
                execute=request.execute,
            )
            if not result.validation.valid and result.sql:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=asdict(result),
                )
            return AskResponse.model_validate(asdict(result))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return app


app = create_app()

