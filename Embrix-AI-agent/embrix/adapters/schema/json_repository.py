"""Atomic JSON persistence for schema snapshots."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from embrix.domain.schema import SchemaSnapshot


class JsonSchemaRepository:
    def __init__(self, path: Path):
        self.path = path

    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> SchemaSnapshot:
        if not self.exists():
            raise FileNotFoundError(f"Schema snapshot not found: {self.path}")
        with self.path.open(encoding="utf-8") as handle:
            return SchemaSnapshot.from_dict(json.load(handle))

    def save(self, snapshot: SchemaSnapshot) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temp_name = tempfile.mkstemp(
            dir=self.path.parent,
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            text=True,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(snapshot.to_dict(), handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass
            raise

