from conftest import FakeDatabase, FakeEmbedder, FakeRepository, sample_snapshot

from embrix.adapters.vector.memory import MemoryVectorIndex
from embrix.domain.schema import ColumnMetadata
from embrix.services.retrieval import SchemaRetrievalService
from embrix.services.schema_sync import SchemaSyncService


def test_schema_sync_preserves_descriptions_and_updates_index():
    old = sample_snapshot()
    new = sample_snapshot()
    new.version_hash = "changed"
    new.tables["sales.orders"].columns.append(ColumnMetadata("created_at", "TIMESTAMP"))
    repository = FakeRepository(old)
    retrieval = SchemaRetrievalService(repository, FakeEmbedder(), MemoryVectorIndex())
    retrieval.sync_index(force=True)
    service = SchemaSyncService(FakeDatabase(new), repository, retrieval)

    result = service.sync()

    assert result.drift_detected
    assert result.modified_tables == ["sales.orders"]
    assert repository.snapshot.tables["sales.orders"].description == "Customer orders"

