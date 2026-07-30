# Embrix AI Agent

Embrix is a modular, schema-aware retrieval and NL-to-SQL service. It retrieves a
small relevant part of a PostgreSQL schema, generates read-only SQL, validates the
query with `EXPLAIN`, optionally executes it, and returns a transport-neutral result.

The core workflow does not import Ollama, ChromaDB, FastAPI, or PostgreSQL-specific
code. Those integrations are adapters selected in `embrix/bootstrap.py`.

## Five-minute setup

Python 3.11 or newer, PostgreSQL, and Ollama are required for the default provider
configuration.

```bash
python -m venv venv
source venv/bin/activate                 # macOS/Linux
# source venv/Scripts/activate           # Git Bash on Windows
pip install -e ".[all,dev]"
cp .env.template .env

ollama pull qwen3.5
ollama pull nomic-embed-text

embrix doctor
embrix schema sync
embrix ask "What are the unpaid invoices by country?"
```

Existing `schema_snapshot.json` and `chroma_db/` data remain supported. A fresh
environment can recreate both with `embrix schema sync` followed, when needed, by
`embrix schema index`.

## HTTP API

```bash
embrix serve --host 127.0.0.1 --port 8000
```

Interactive documentation is available at `http://127.0.0.1:8000/docs`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/v1/health` | Process liveness |
| `GET` | `/v1/ready` | Dependency readiness |
| `GET` | `/v1/schema` | Snapshot version and table count |
| `POST` | `/v1/schema/sync` | Introspect, diff, persist, and incrementally reindex |
| `POST` | `/v1/schema/index` | Rebuild the vector index |
| `POST` | `/v1/retrieval` | Retrieve relevant schema tables |
| `POST` | `/v1/query/generate` | Retrieve schema and generate SQL |
| `POST` | `/v1/query/validate` | Apply the read-only gate and PostgreSQL `EXPLAIN` |
| `POST` | `/v1/query/ask` | Run retrieval, generation, retries, and optional execution |

Example:

```bash
curl -X POST http://127.0.0.1:8000/v1/query/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Total orders by customer","execute":false}'
```

## Architecture

```text
CLI / FastAPI
     │
     ▼
NL2SQLService ──► SchemaRetrievalService ──► Embedder + VectorIndex
     │                         │
     │                         └────────────► SchemaRepository
     ├──────────► SQLGenerator
     └──────────► Database (validate + execute)
```

- `embrix/domain`: pure schema and result types.
- `embrix/ports`: small provider interfaces.
- `embrix/services`: provider-independent application behavior.
- `embrix/adapters`: PostgreSQL, JSON, Ollama, and Chroma implementations.
- `embrix/api` and `embrix/cli.py`: thin transports.
- `embrix/bootstrap.py`: provider selection and dependency wiring.

See [architecture](docs/architecture.md), [configuration](docs/configuration.md),
[development](docs/development.md), and
[schema drift operations](docs/operations/schema-drift.md).

## Safety defaults

- Only one `SELECT` or read-only `WITH` statement is accepted.
- Every query is validated using PostgreSQL `EXPLAIN` before execution.
- Execution results are capped by `EMBRIX_QUERY_MAX_ROWS`.
- Database statement time is capped.
- Schema introspection does not count or sample table rows by default.
- Validation failures are recorded as JSON Lines without query results.

The lexical read-only gate is intentionally conservative, but it is not a database
permission boundary. Production deployments should also use a PostgreSQL role with
read-only privileges.
