"""Schema diffing and incremental snapshot/vector synchronization."""

from __future__ import annotations

import hashlib

from embrix.domain.results import DriftResult
from embrix.domain.schema import SchemaSnapshot, TableMetadata
from embrix.ports.database import Database
from embrix.ports.schema_repository import SchemaRepository
from embrix.services.retrieval import SchemaRetrievalService


def _structure(table: TableMetadata) -> tuple:
    return (
        tuple((column.name, column.data_type, column.nullable) for column in table.columns),
        tuple(table.primary_key),
        tuple(
            (
                key.source_column,
                key.target_schema,
                key.target_table,
                key.target_column,
            )
            for key in table.foreign_keys
        ),
    )


def _snapshot_hash(snapshot: SchemaSnapshot) -> str:
    structure = [
        (name, _structure(table))
        for name, table in sorted(snapshot.tables.items())
    ]
    return hashlib.sha256(repr(structure).encode("utf-8")).hexdigest()


class SchemaSyncService:
    def __init__(
        self,
        database: Database,
        repository: SchemaRepository,
        retrieval: SchemaRetrievalService,
        include_counts: bool = False,
        sample_rows: int = 0,
    ):
        self.database = database
        self.repository = repository
        self.retrieval = retrieval
        self.include_counts = include_counts
        self.sample_rows = sample_rows

    def sync(
        self,
        target_schemas: list[str] | None = None,
        force_reindex: bool = False,
    ) -> DriftResult:
        old = self.repository.load() if self.repository.exists() else SchemaSnapshot()
        live = self.database.introspect(
            target_schemas=target_schemas,
            include_counts=self.include_counts,
            sample_rows=self.sample_rows,
        )
        new = self._merge_scoped_snapshot(old, live, target_schemas)

        old_names = set(old.tables)
        new_names = set(new.tables)
        added = new_names - old_names
        removed = old_names - new_names
        modified = {
            name
            for name in old_names & new_names
            if _structure(old.tables[name]) != _structure(new.tables[name])
        }

        if not (added or removed or modified) and old.version_hash == new.version_hash:
            index_result = self.retrieval.sync_index(snapshot=new, force=force_reindex)
            return DriftResult(
                drift_detected=False,
                message=(
                    "No schema drift detected. "
                    f"Index upserts: {index_result['upserted']}; "
                    f"deletions: {index_result['deleted']}."
                ),
            )

        self._preserve_descriptions(old, new)
        self.repository.save(new)
        changed = added | modified
        self.retrieval.sync_index(
            snapshot=new,
            changed_ids=changed,
            removed_ids=removed,
            force=force_reindex,
        )
        return DriftResult(
            drift_detected=True,
            added_tables=sorted(added),
            removed_tables=sorted(removed),
            modified_tables=sorted(modified),
            message=(
                f"Schema synchronized: {len(added)} added, "
                f"{len(modified)} modified, {len(removed)} removed."
            ),
        )

    @staticmethod
    def _merge_scoped_snapshot(
        old: SchemaSnapshot,
        live: SchemaSnapshot,
        target_schemas: list[str] | None,
    ) -> SchemaSnapshot:
        """Preserve tables that were intentionally outside a scoped introspection."""
        if not target_schemas:
            return live

        scope = set(target_schemas)
        merged_tables = {
            name: table
            for name, table in old.tables.items()
            if table.schema_name not in scope
        }
        merged_tables.update(live.tables)
        merged = SchemaSnapshot(
            tables=merged_tables,
            last_synced_at=live.last_synced_at,
        )
        merged.version_hash = _snapshot_hash(merged)
        return merged

    @staticmethod
    def _preserve_descriptions(old: SchemaSnapshot, new: SchemaSnapshot) -> None:
        for name, new_table in new.tables.items():
            old_table = old.tables.get(name)
            if not old_table:
                continue
            new_table.description = old_table.description
            old_columns = {column.name: column for column in old_table.columns}
            for column in new_table.columns:
                previous = old_columns.get(column.name)
                if previous:
                    column.description = previous.description
