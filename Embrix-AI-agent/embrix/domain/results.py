"""Results shared by CLI, API, and application services."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from embrix.domain.schema import TableMetadata


@dataclass(slots=True)
class RetrievalResult:
    tables: list[TableMetadata]
    scores: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class GeneratedQuery:
    sql: str
    provider: str
    model: str


@dataclass(slots=True)
class ValidationResult:
    valid: bool
    error: str | None = None
    explain_plan: str | None = None


@dataclass(slots=True)
class QueryExecutionResult:
    columns: list[str] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    truncated: bool = False


@dataclass(slots=True)
class AskResult:
    question: str
    retrieved_tables: list[str]
    sql: str | None
    validation: ValidationResult
    execution: QueryExecutionResult | None = None
    attempts: int = 0
    error: str | None = None
    duration_seconds: float = 0.0


@dataclass(slots=True)
class DriftResult:
    drift_detected: bool
    added_tables: list[str] = field(default_factory=list)
    removed_tables: list[str] = field(default_factory=list)
    modified_tables: list[str] = field(default_factory=list)
    message: str = ""

