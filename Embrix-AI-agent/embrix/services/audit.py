"""Validation failure recording isolated from query validation itself."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path


class JsonlAuditLogger:
    def __init__(self, path: Path):
        self.path = path

    def log_failure(self, question: str, sql: str, error: str, tables: list[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "question": question,
            "attempted_sql": sql,
            "error": error,
            "retrieved_tables": tables,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

