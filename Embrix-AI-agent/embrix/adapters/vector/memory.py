"""Dependency-free vector index for tests and small development snapshots."""

from __future__ import annotations

import math

from embrix.ports.vector_index import VectorDocument, VectorMatch


class MemoryVectorIndex:
    def __init__(self):
        self._documents: dict[str, VectorDocument] = {}

    def upsert(self, documents: list[VectorDocument]) -> None:
        self._documents.update({document.id: document for document in documents})

    def delete(self, ids: list[str]) -> None:
        for document_id in ids:
            self._documents.pop(document_id, None)

    def search(self, vector: list[float], limit: int) -> list[VectorMatch]:
        matches = [
            VectorMatch(id=document.id, score=self._cosine(vector, document.vector))
            for document in self._documents.values()
        ]
        return sorted(matches, key=lambda match: (-match.score, match.id))[:limit]

    def ids(self) -> set[str]:
        return set(self._documents)

    def healthcheck(self) -> bool:
        return True

    @staticmethod
    def _cosine(left: list[float], right: list[float]) -> float:
        if len(left) != len(right) or not left:
            return 0.0
        numerator = sum(a * b for a, b in zip(left, right, strict=True))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if not left_norm or not right_norm:
            return 0.0
        return numerator / (left_norm * right_norm)

