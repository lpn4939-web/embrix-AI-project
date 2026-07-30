"""Pure schema metadata models with no persistence or provider dependencies."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(slots=True)
class ColumnMetadata:
    name: str
    data_type: str
    nullable: bool = True
    description: str = ""
    sample_values: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ColumnMetadata:
        return cls(
            name=value["name"],
            data_type=value["data_type"],
            nullable=value.get("nullable", True),
            description=value.get("description", ""),
            sample_values=value.get("sample_values", []),
        )


@dataclass(slots=True)
class ForeignKey:
    source_column: str
    target_schema: str
    target_table: str
    target_column: str

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ForeignKey:
        return cls(**value)


@dataclass(slots=True)
class TableMetadata:
    schema_name: str
    table_name: str
    description: str = ""
    columns: list[ColumnMetadata] = field(default_factory=list)
    primary_key: list[str] = field(default_factory=list)
    foreign_keys: list[ForeignKey] = field(default_factory=list)
    row_count: int | None = None

    @property
    def qualified_name(self) -> str:
        return f"{self.schema_name}.{self.table_name}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> TableMetadata:
        return cls(
            schema_name=value["schema_name"],
            table_name=value["table_name"],
            description=value.get("description", ""),
            columns=[ColumnMetadata.from_dict(item) for item in value.get("columns", [])],
            primary_key=value.get("primary_key", []),
            foreign_keys=[ForeignKey.from_dict(item) for item in value.get("foreign_keys", [])],
            row_count=value.get("row_count"),
        )


@dataclass(slots=True)
class SchemaSnapshot:
    tables: dict[str, TableMetadata] = field(default_factory=dict)
    version_hash: str = ""
    last_synced_at: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "tables": {name: table.to_dict() for name, table in self.tables.items()},
            "version_hash": self.version_hash,
            "last_synced_at": self.last_synced_at,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> SchemaSnapshot:
        return cls(
            tables={
                name: TableMetadata.from_dict(table)
                for name, table in value.get("tables", {}).items()
            },
            version_hash=value.get("version_hash", ""),
            last_synced_at=value.get("last_synced_at", ""),
        )

