from __future__ import annotations

from typing import Protocol

from embrix.domain.schema import SchemaSnapshot


class SchemaRepository(Protocol):
    def load(self) -> SchemaSnapshot: ...

    def save(self, snapshot: SchemaSnapshot) -> None: ...

    def exists(self) -> bool: ...

