from __future__ import annotations

from typing import Protocol

from embrix.domain.results import QueryExecutionResult, ValidationResult
from embrix.domain.schema import SchemaSnapshot


class Database(Protocol):
    def healthcheck(self) -> bool: ...

    def introspect(
        self,
        target_schemas: list[str] | None = None,
        include_counts: bool = False,
        sample_rows: int = 0,
    ) -> SchemaSnapshot: ...

    def validate(self, sql: str) -> ValidationResult: ...

    def execute(self, sql: str, max_rows: int) -> QueryExecutionResult: ...

