# Development

## Environment

```bash
python -m venv venv
source venv/bin/activate
pip install -e ".[all,dev]"
```

## Verification

```bash
pytest
ruff check embrix tests
python -m compileall -q embrix tests
```

Unit tests use an in-memory vector index and fake providers, so they do not require
PostgreSQL, Ollama, or ChromaDB. Integration tests should be separately marked and
must not depend on the production snapshot.

## Adding an adapter

1. Identify the protocol under `embrix/ports`.
2. Add the implementation under the matching `embrix/adapters` package.
3. Add unit tests against the protocol behavior.
4. Add configuration fields and a branch in `bootstrap.py`.
5. Document provider-specific setup here.

No changes should be required in `NL2SQLService` or `SchemaRetrievalService`.

## Historical documents

`nl2sql_validation_plan.md` and `schema_drift_workflow.md` describe the earlier
implementation plan. They remain as migration references; current operational and
architectural guidance lives under `docs/`.

