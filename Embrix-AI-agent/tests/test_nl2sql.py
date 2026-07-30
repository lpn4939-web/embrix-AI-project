from conftest import (
    FakeAuditLogger,
    FakeDatabase,
    FakeEmbedder,
    FakeGenerator,
    FakeRepository,
    sample_snapshot,
)

from embrix.adapters.vector.memory import MemoryVectorIndex
from embrix.domain.results import ValidationResult
from embrix.services.nl2sql import NL2SQLService
from embrix.services.retrieval import SchemaRetrievalService


def build_service(database, generator, logger):
    retrieval = SchemaRetrievalService(
        FakeRepository(sample_snapshot()),
        FakeEmbedder(),
        MemoryVectorIndex(),
    )
    retrieval.sync_index(force=True)
    return NL2SQLService(retrieval, generator, database, logger, max_retries=2)


def test_ask_retries_validation_then_executes():
    database = FakeDatabase()
    database.validations = [
        ValidationResult(valid=False, error="column missing"),
        ValidationResult(valid=True, explain_plan="ok"),
    ]
    logger = FakeAuditLogger()
    service = build_service(
        database,
        FakeGenerator(["SELECT missing FROM sales.orders;", "SELECT count(*) FROM sales.orders;"]),
        logger,
    )

    result = service.ask("count orders")

    assert result.validation.valid
    assert result.attempts == 2
    assert result.execution.rows == [{"count": 2}]
    assert len(logger.failures) == 1


def test_generate_does_not_execute():
    database = FakeDatabase()
    service = build_service(
        database,
        FakeGenerator(["SELECT count(*) FROM sales.orders;"]),
        FakeAuditLogger(),
    )

    sql, tables = service.generate("count orders")

    assert sql.startswith("SELECT")
    assert "sales.orders" in tables

