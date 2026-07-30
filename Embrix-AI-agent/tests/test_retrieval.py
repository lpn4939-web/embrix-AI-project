from conftest import FakeEmbedder, FakeRepository, sample_snapshot

from embrix.adapters.vector.memory import MemoryVectorIndex
from embrix.services.retrieval import SchemaRetrievalService


def test_index_and_retrieve_with_fk_expansion():
    repository = FakeRepository(sample_snapshot())
    service = SchemaRetrievalService(repository, FakeEmbedder(), MemoryVectorIndex())
    assert service.sync_index(force=True) == {"upserted": 2, "deleted": 0}

    result = service.retrieve("orders", top_k=1, expand_foreign_keys=True)

    assert [table.qualified_name for table in result.tables] == [
        "sales.customers",
        "sales.orders",
    ]


def test_incremental_sync_deletes_removed_documents():
    repository = FakeRepository(sample_snapshot())
    index = MemoryVectorIndex()
    service = SchemaRetrievalService(repository, FakeEmbedder(), index)
    service.sync_index(force=True)

    del repository.snapshot.tables["sales.orders"]
    result = service.sync_index(
        snapshot=repository.snapshot,
        changed_ids=set(),
        removed_ids={"sales.orders"},
    )

    assert result == {"upserted": 0, "deleted": 1}
    assert index.ids() == {"sales.customers"}

