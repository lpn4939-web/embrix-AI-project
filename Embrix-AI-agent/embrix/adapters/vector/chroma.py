"""ChromaDB vector index adapter."""

from __future__ import annotations

from pathlib import Path

from embrix.ports.vector_index import VectorDocument, VectorMatch


class ChromaVectorIndex:
    def __init__(self, path: Path, collection_name: str):
        try:
            import chromadb
        except ImportError as exc:
            raise RuntimeError(
                "ChromaDB is not installed. Install with: pip install -e '.[chroma]'"
            ) from exc
        path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(path))
        self.collection = client.get_or_create_collection(name=collection_name)

    def upsert(self, documents: list[VectorDocument]) -> None:
        if not documents:
            return
        self.collection.upsert(
            ids=[document.id for document in documents],
            documents=[document.text for document in documents],
            embeddings=[document.vector for document in documents],
            metadatas=[document.metadata for document in documents],
        )

    def delete(self, ids: list[str]) -> None:
        if ids:
            self.collection.delete(ids=ids)

    def search(self, vector: list[float], limit: int) -> list[VectorMatch]:
        if not self.collection.count():
            return []
        results = self.collection.query(
            query_embeddings=[vector],
            n_results=min(limit, self.collection.count()),
            include=["distances"],
        )
        ids = results.get("ids", [[]])[0]
        distances = results.get("distances", [[]])[0]
        return [
            VectorMatch(id=document_id, score=1.0 - float(distance))
            for document_id, distance in zip(ids, distances, strict=True)
        ]

    def ids(self) -> set[str]:
        return set(self.collection.get(include=[])["ids"])

    def healthcheck(self) -> bool:
        try:
            self.collection.count()
            return True
        except Exception:
            return False

