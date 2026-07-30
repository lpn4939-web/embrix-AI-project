"""The single end-to-end NL-to-SQL application use case."""

from __future__ import annotations

import time

from embrix.domain.results import AskResult, ValidationResult
from embrix.ports.database import Database
from embrix.ports.llm import SQLGenerator
from embrix.services.audit import JsonlAuditLogger
from embrix.services.retrieval import SchemaRetrievalService, format_table_document


class NL2SQLService:
    def __init__(
        self,
        retrieval: SchemaRetrievalService,
        generator: SQLGenerator,
        database: Database,
        audit_logger: JsonlAuditLogger,
        default_top_k: int = 5,
        expand_foreign_keys: bool = True,
        max_retries: int = 2,
        max_rows: int = 500,
    ):
        self.retrieval = retrieval
        self.generator = generator
        self.database = database
        self.audit_logger = audit_logger
        self.default_top_k = default_top_k
        self.expand_foreign_keys = expand_foreign_keys
        self.max_retries = max_retries
        self.max_rows = max_rows

    def generate(self, question: str, top_k: int | None = None) -> tuple[str, list[str]]:
        retrieved = self.retrieval.retrieve(
            question,
            top_k=top_k or self.default_top_k,
            expand_foreign_keys=self.expand_foreign_keys,
        )
        table_names = [table.qualified_name for table in retrieved.tables]
        context = "\n\n".join(format_table_document(table) for table in retrieved.tables)
        generated = self.generator.generate(question, context)
        return generated.sql, table_names

    def ask(
        self,
        question: str,
        top_k: int | None = None,
        execute: bool = True,
    ) -> AskResult:
        started = time.monotonic()
        retrieved = self.retrieval.retrieve(
            question,
            top_k=top_k or self.default_top_k,
            expand_foreign_keys=self.expand_foreign_keys,
        )
        table_names = [table.qualified_name for table in retrieved.tables]
        context = "\n\n".join(format_table_document(table) for table in retrieved.tables)
        previous_error: str | None = None
        sql: str | None = None
        validation = ValidationResult(valid=False, error="Query was not generated.")

        for attempt in range(1, self.max_retries + 2):
            try:
                sql = self.generator.generate(question, context, previous_error).sql
            except Exception as exc:
                return AskResult(
                    question=question,
                    retrieved_tables=table_names,
                    sql=None,
                    validation=validation,
                    attempts=attempt,
                    error=str(exc),
                    duration_seconds=round(time.monotonic() - started, 3),
                )
            validation = self.database.validate(sql)
            if validation.valid:
                execution = None
                error = None
                if execute:
                    try:
                        execution = self.database.execute(sql, self.max_rows)
                    except Exception as exc:
                        error = f"Query execution failed: {exc}"
                return AskResult(
                    question=question,
                    retrieved_tables=table_names,
                    sql=sql,
                    validation=validation,
                    execution=execution,
                    attempts=attempt,
                    error=error,
                    duration_seconds=round(time.monotonic() - started, 3),
                )
            previous_error = validation.error
            self.audit_logger.log_failure(
                question,
                sql,
                validation.error or "Unknown validation failure",
                table_names,
            )

        return AskResult(
            question=question,
            retrieved_tables=table_names,
            sql=sql,
            validation=validation,
            attempts=self.max_retries + 1,
            error=f"SQL validation failed after {self.max_retries + 1} attempts.",
            duration_seconds=round(time.monotonic() - started, 3),
        )

