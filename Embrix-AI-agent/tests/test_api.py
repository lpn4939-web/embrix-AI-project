from types import SimpleNamespace

from conftest import FakeDatabase, FakeEmbedder, FakeRepository, sample_snapshot
from fastapi.testclient import TestClient

from embrix.adapters.vector.memory import MemoryVectorIndex
from embrix.api.app import app
from embrix.bootstrap import get_container
from embrix.services.retrieval import SchemaRetrievalService


def test_health_and_schema_endpoints():
    repository = FakeRepository(sample_snapshot())
    vector_index = MemoryVectorIndex()
    retrieval = SchemaRetrievalService(repository, FakeEmbedder(), vector_index)
    retrieval.sync_index(force=True)
    container = SimpleNamespace(
        repository=repository,
        database=FakeDatabase(),
        generator=SimpleNamespace(healthcheck=lambda: True),
        embedder=FakeEmbedder(),
        vector_index=vector_index,
        retrieval=retrieval,
    )
    app.dependency_overrides[get_container] = lambda: container
    try:
        client = TestClient(app)

        assert client.get("/v1/health").json() == {"status": "ok"}
        readiness = client.get("/v1/ready")
        assert readiness.status_code == 200
        assert readiness.json()["ready"] is True

        schema = client.get("/v1/schema")
        assert schema.status_code == 200
        assert schema.json()["table_count"] == 2
    finally:
        app.dependency_overrides.clear()
