from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(slots=True)
class VectorDocument:
    id: str
    text: str
    vector: list[float]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class VectorMatch:
    id: str
    score: float


class VectorIndex(Protocol):
    def upsert(self, documents: list[VectorDocument]) -> None: ...

    def delete(self, ids: list[str]) -> None: ...

    def search(self, vector: list[float], limit: int) -> list[VectorMatch]: ...

    def ids(self) -> set[str]: ...

    def healthcheck(self) -> bool: ...

