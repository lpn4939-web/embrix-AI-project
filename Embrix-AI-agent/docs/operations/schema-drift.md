# Schema drift

Every trigger calls the same `SchemaSyncService.sync` operation.

## Manual

```bash
embrix schema sync
```

The operation performs structural introspection, diffs snapshots, preserves existing
descriptions, writes the snapshot atomically, upserts added or modified table vectors,
and deletes removed table vectors.

## API

```http
POST /v1/schema/sync
Content-Type: application/json

{"schemas": ["sales", "billing"], "force_reindex": false}
```

## Service startup

A hosting application may call the sync service during its lifespan hook before
accepting traffic. This project does not force startup synchronization because some
deployments intentionally operate from a last-known snapshot while the database is
temporarily unavailable.

## Scheduled sync

Call the API endpoint or CLI command from the deployment's existing scheduler. Avoid
adding an in-process scheduler unless this API is guaranteed to run as a single
instance; otherwise each replica will perform duplicate work.

## Reactive sync

Validation failures are written to `validation_failures.log`. A hosting application
can aggregate these events and request schema sync after repeated missing-relation or
missing-column errors. Keep this policy outside the database adapter and retrieval
service.

