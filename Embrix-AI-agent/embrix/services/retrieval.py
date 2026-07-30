"""Schema indexing, semantic retrieval, and deterministic FK expansion."""

from __future__ import annotations

from embrix.domain.results import RetrievalResult
from embrix.domain.schema import SchemaSnapshot, TableMetadata
from embrix.ports.embeddings import Embedder
from embrix.ports.schema_repository import SchemaRepository
from embrix.ports.vector_index import VectorDocument, VectorIndex


def format_table_document(table: TableMetadata) -> str:
    columns = ", ".join(
        f"{column.name} ({column.data_type}): {column.description}".strip()
        for column in table.columns
    )
    foreign_keys = ", ".join(
        f"{key.source_column} -> {key.target_schema}.{key.target_table}.{key.target_column}"
        for key in table.foreign_keys
    )
    parts = [
        f"Table: {table.qualified_name}",
        f"Description: {table.description}",
        f"Columns: {columns}",
    ]
    if foreign_keys:
        parts.append(f"Foreign keys: {foreign_keys}")
    return "\n".join(parts)


class SchemaRetrievalService:
    def __init__(
        self,
        repository: SchemaRepository,
        embedder: Embedder,
        index: VectorIndex,
    ):
        self.repository = repository
        self.embedder = embedder
        self.index = index

    def sync_index(
        self,
        snapshot: SchemaSnapshot | None = None,
        changed_ids: set[str] | None = None,
        removed_ids: set[str] | None = None,
        force: bool = False,
        embedding_batch_size: int = 32,
    ) -> dict[str, int]:
        snapshot = snapshot or self.repository.load()
        existing_ids = self.index.ids()
        if force:
            table_ids = set(snapshot.tables)
        elif changed_ids is not None:
            table_ids = changed_ids & set(snapshot.tables)
        else:
            table_ids = set(snapshot.tables) - existing_ids

        removed = set(removed_ids or set())
        if force:
            removed |= existing_ids - set(snapshot.tables)
        self.index.delete(sorted(removed))

        ordered_ids = sorted(table_ids)
        texts = [format_table_document(snapshot.tables[table_id]) for table_id in ordered_ids]
        vectors: list[list[float]] = []
        for start in range(0, len(texts), embedding_batch_size):
            vectors.extend(
                self.embedder.embed(texts[start : start + embedding_batch_size])
            )
        if len(vectors) != len(texts):
            raise RuntimeError("Embedding provider returned an unexpected number of vectors")
        self.index.upsert(
            [
                VectorDocument(
                    id=table_id,
                    text=document,
                    vector=vector,
                    metadata={
                        "schema": snapshot.tables[table_id].schema_name,
                        "table": snapshot.tables[table_id].table_name,
                    },
                )
                for table_id, document, vector in zip(
                    ordered_ids, texts, vectors, strict=True
                )
            ]
        )
        return {"upserted": len(ordered_ids), "deleted": len(removed)}

    def retrieve(
        self,
        question: str,
        top_k: int = 5,
        expand_foreign_keys: bool = True,
    ) -> RetrievalResult:
        snapshot = self.repository.load()
        vectors = self.embedder.embed([question])
        if not vectors:
            raise RuntimeError("Embedding provider returned no query vector")
        matches = self.index.search(vectors[0], top_k)
        selected = {match.id for match in matches if match.id in snapshot.tables}
        scores = {match.id: match.score for match in matches}

        if expand_foreign_keys:
            selected |= self._fk_neighbors(selected, snapshot)

        tables = [snapshot.tables[name] for name in sorted(selected)]
        return RetrievalResult(tables=tables, scores=scores)

    @staticmethod
    def _fk_neighbors(selected: set[str], snapshot: SchemaSnapshot) -> set[str]:
        neighbors: set[str] = set()
        for name in selected:
            table = snapshot.tables.get(name)
            if not table:
                continue
            for foreign_key in table.foreign_keys:
                target = f"{foreign_key.target_schema}.{foreign_key.target_table}"
                if target in snapshot.tables:
                    neighbors.add(target)
        for name, table in snapshot.tables.items():
            if any(
                f"{key.target_schema}.{key.target_table}" in selected
                for key in table.foreign_keys
            ):
                neighbors.add(name)
        return neighbors
