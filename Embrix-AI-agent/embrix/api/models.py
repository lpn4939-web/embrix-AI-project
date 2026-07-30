"""HTTP request/response contracts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=10_000)
    top_k: int | None = Field(default=None, ge=1, le=50)


class AskRequest(QuestionRequest):
    execute: bool = True


class ValidateRequest(BaseModel):
    sql: str = Field(min_length=1, max_length=100_000)


class SchemaSyncRequest(BaseModel):
    schemas: list[str] | None = None
    force_reindex: bool = False


class QueryExecutionResponse(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    truncated: bool


class ValidationResponse(BaseModel):
    valid: bool
    error: str | None = None
    explain_plan: str | None = None


class AskResponse(BaseModel):
    question: str
    retrieved_tables: list[str]
    sql: str | None
    validation: ValidationResponse
    execution: QueryExecutionResponse | None = None
    attempts: int
    error: str | None = None
    duration_seconds: float

