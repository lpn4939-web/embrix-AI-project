from __future__ import annotations

from dataclasses import dataclass

from embrix.domain.results import GeneratedQuery, QueryExecutionResult, ValidationResult
from embrix.domain.schema import ColumnMetadata, ForeignKey, SchemaSnapshot, TableMetadata


def sample_snapshot() -> SchemaSnapshot:
    customers = TableMetadata(
        schema_name="sales",
        table_name="customers",
        description="Customers",
        columns=[
            ColumnMetadata("id", "INTEGER", nullable=False),
            ColumnMetadata("name", "TEXT"),
        ],
        primary_key=["id"],
    )
    orders = TableMetadata(
        schema_name="sales",
        table_name="orders",
        description="Customer orders",
        columns=[
            ColumnMetadata("id", "INTEGER", nullable=False),
            ColumnMetadata("customer_id", "INTEGER"),
            ColumnMetadata("total", "NUMERIC"),
        ],
        primary_key=["id"],
        foreign_keys=[ForeignKey("customer_id", "sales", "customers", "id")],
    )
    return SchemaSnapshot(
        tables={
            customers.qualified_name: customers,
            orders.qualified_name: orders,
        },
        version_hash="fixture",
        last_synced_at="2026-01-01T00:00:00+00:00",
    )


class FakeRepository:
    def __init__(self, snapshot: SchemaSnapshot | None = None):
        self.snapshot = snapshot

    def exists(self) -> bool:
        return self.snapshot is not None

    def load(self) -> SchemaSnapshot:
        if self.snapshot is None:
            raise FileNotFoundError
        return self.snapshot

    def save(self, snapshot: SchemaSnapshot) -> None:
        self.snapshot = snapshot


class FakeEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [
            [
                float("order" in text.lower()),
                float("customer" in text.lower()),
                1.0,
            ]
            for text in texts
        ]

    def healthcheck(self) -> bool:
        return True


class FakeGenerator:
    def __init__(self, queries: list[str]):
        self.queries = iter(queries)

    def generate(self, question, schema_context, previous_error=None):
        return GeneratedQuery(next(self.queries), "fake", "fake")

    def healthcheck(self) -> bool:
        return True


class FakeDatabase:
    def __init__(self, snapshot: SchemaSnapshot | None = None):
        self.snapshot = snapshot or sample_snapshot()
        self.validations: list[ValidationResult] = [ValidationResult(valid=True)]

    def healthcheck(self) -> bool:
        return True

    def introspect(self, target_schemas=None, include_counts=False, sample_rows=0):
        return self.snapshot

    def validate(self, sql: str) -> ValidationResult:
        if len(self.validations) > 1:
            return self.validations.pop(0)
        return self.validations[0]

    def execute(self, sql: str, max_rows: int) -> QueryExecutionResult:
        return QueryExecutionResult(columns=["count"], rows=[{"count": 2}])


@dataclass
class FakeAuditLogger:
    failures: list[tuple] = None

    def __post_init__(self):
        self.failures = []

    def log_failure(self, question, sql, error, tables):
        self.failures.append((question, sql, error, tables))

