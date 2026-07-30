"""PostgreSQL introspection, validation, and read-only execution adapter."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from embrix.domain.results import QueryExecutionResult, ValidationResult
from embrix.domain.schema import ColumnMetadata, ForeignKey, SchemaSnapshot, TableMetadata

EXCLUDED_SCHEMAS = frozenset({"information_schema", "pg_catalog", "pg_toast"})
FORBIDDEN_SQL = re.compile(
    r"\b(ALTER|ANALYZE|CALL|COPY|CREATE|DELETE|DO|DROP|EXECUTE|GRANT|"
    r"INSERT|LOCK|MERGE|REFRESH|REINDEX|REVOKE|SET|TRUNCATE|UPDATE|VACUUM)\b",
    re.IGNORECASE,
)


def is_read_only_sql(sql: str) -> bool:
    """Conservative read-only gate applied before EXPLAIN or execution."""
    cleaned = re.sub(r"--[^\n]*", "", sql)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL).strip()
    statements = [part for part in cleaned.split(";") if part.strip()]
    if len(statements) != 1 or FORBIDDEN_SQL.search(cleaned):
        return False
    return bool(re.match(r"^(SELECT|WITH)\b", cleaned, flags=re.IGNORECASE))


class PostgresDatabase:
    def __init__(
        self,
        database_url: str,
        statement_timeout_ms: int = 30_000,
        engine: Engine | None = None,
    ):
        self.statement_timeout_ms = statement_timeout_ms
        self.engine = engine or create_engine(database_url, pool_pre_ping=True)

    def healthcheck(self) -> bool:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def introspect(
        self,
        target_schemas: list[str] | None = None,
        include_counts: bool = False,
        sample_rows: int = 0,
    ) -> SchemaSnapshot:
        inspector = inspect(self.engine)
        schemas = target_schemas or [
            schema
            for schema in inspector.get_schema_names()
            if schema not in EXCLUDED_SCHEMAS
        ]
        tables: dict[str, TableMetadata] = {}

        with self.engine.connect() as connection:
            for schema in sorted(schemas):
                for table_name in sorted(inspector.get_table_names(schema=schema)):
                    qualified_name = f"{schema}.{table_name}"
                    raw_columns = inspector.get_columns(table_name, schema=schema)
                    columns = [
                        ColumnMetadata(
                            name=column["name"],
                            data_type=str(column["type"]),
                            nullable=bool(column.get("nullable", True)),
                            description=column.get("comment") or "",
                        )
                        for column in raw_columns
                    ]
                    primary_key = (
                        inspector.get_pk_constraint(table_name, schema=schema).get(
                            "constrained_columns"
                        )
                        or []
                    )
                    foreign_keys = self._foreign_keys(inspector, schema, table_name)
                    row_count = None

                    quoted = (
                        f"{inspector.bind.dialect.identifier_preparer.quote(schema)}."
                        f"{inspector.bind.dialect.identifier_preparer.quote(table_name)}"
                    )
                    if include_counts:
                        row_count = int(
                            connection.execute(text(f"SELECT COUNT(*) FROM {quoted}")).scalar()
                            or 0
                        )
                    if sample_rows > 0:
                        result = connection.execute(
                            text(f"SELECT * FROM {quoted} LIMIT :sample_rows"),
                            {"sample_rows": sample_rows},
                        )
                        rows = result.fetchall()
                        for index, column in enumerate(columns):
                            column.sample_values = [
                                str(row[index])[:100]
                                for row in rows
                                if row[index] is not None
                            ]

                    tables[qualified_name] = TableMetadata(
                        schema_name=schema,
                        table_name=table_name,
                        columns=columns,
                        primary_key=list(primary_key),
                        foreign_keys=foreign_keys,
                        row_count=row_count,
                    )

        version_hash = self._version_hash(tables)
        return SchemaSnapshot(
            tables=tables,
            version_hash=version_hash,
            last_synced_at=datetime.now(UTC).isoformat(),
        )

    def validate(self, sql: str) -> ValidationResult:
        if not is_read_only_sql(sql):
            return ValidationResult(
                valid=False,
                error="Only one read-only SELECT or WITH query is permitted.",
            )
        clean_sql = sql.strip().rstrip(";")
        try:
            with self.engine.begin() as connection:
                connection.execute(
                    text(
                        f"SET LOCAL statement_timeout = "
                        f"'{int(self.statement_timeout_ms)}ms'"
                    )
                )
                result = connection.execute(text(f"EXPLAIN {clean_sql}"))
                plan = "\n".join(str(row[0]) for row in result.fetchall())
            return ValidationResult(valid=True, explain_plan=plan)
        except Exception as exc:
            return ValidationResult(valid=False, error=str(exc))

    def execute(self, sql: str, max_rows: int) -> QueryExecutionResult:
        validation = self.validate(sql)
        if not validation.valid:
            raise ValueError(validation.error)
        clean_sql = sql.strip().rstrip(";")
        wrapped = f"SELECT * FROM ({clean_sql}) AS embrix_result LIMIT :embrix_limit"
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    f"SET LOCAL statement_timeout = "
                    f"'{int(self.statement_timeout_ms)}ms'"
                )
            )
            result = connection.execute(text(wrapped), {"embrix_limit": max_rows + 1})
            mappings = [dict(row) for row in result.mappings().fetchall()]
        return QueryExecutionResult(
            columns=list(mappings[0]) if mappings else list(result.keys()),
            rows=mappings[:max_rows],
            truncated=len(mappings) > max_rows,
        )

    @staticmethod
    def _foreign_keys(inspector: Any, schema: str, table_name: str) -> list[ForeignKey]:
        relationships: list[ForeignKey] = []
        for foreign_key in inspector.get_foreign_keys(table_name, schema=schema):
            referred_schema = foreign_key.get("referred_schema") or schema
            source_columns = foreign_key.get("constrained_columns") or []
            target_columns = foreign_key.get("referred_columns") or []
            for source, target in zip(source_columns, target_columns, strict=False):
                relationships.append(
                    ForeignKey(
                        source_column=source,
                        target_schema=referred_schema,
                        target_table=foreign_key["referred_table"],
                        target_column=target,
                    )
                )
        return relationships

    @staticmethod
    def _version_hash(tables: dict[str, TableMetadata]) -> str:
        structural_data = []
        for qualified_name, table in sorted(tables.items()):
            structural_data.append(
                (
                    qualified_name,
                    [(column.name, column.data_type, column.nullable) for column in table.columns],
                    table.primary_key,
                    [
                        (
                            foreign_key.source_column,
                            foreign_key.target_schema,
                            foreign_key.target_table,
                            foreign_key.target_column,
                        )
                        for foreign_key in table.foreign_keys
                    ],
                )
            )
        return hashlib.sha256(repr(structural_data).encode("utf-8")).hexdigest()
