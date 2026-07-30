# Configuration

Settings are defined in `embrix/config.py`, use the `EMBRIX_` prefix, and may be
provided through environment variables or `.env`.

Important settings:

| Setting | Default | Description |
|---|---|---|
| `EMBRIX_DATABASE_URL` | local PostgreSQL | SQLAlchemy database URL |
| `EMBRIX_LLM_PROVIDER` | `ollama` | SQL generator adapter |
| `EMBRIX_LLM_MODEL` | `qwen3.5` | SQL generation model |
| `EMBRIX_EMBEDDING_PROVIDER` | `ollama` | Embedding adapter |
| `EMBRIX_EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model |
| `EMBRIX_VECTOR_PROVIDER` | `chroma` | `chroma` or dependency-free `memory` |
| `EMBRIX_SNAPSHOT_PATH` | `schema_snapshot.json` | Snapshot location |
| `EMBRIX_RETRIEVAL_TOP_K` | `5` | Semantic matches before FK expansion |
| `EMBRIX_QUERY_MAX_RETRIES` | `2` | Corrections after the initial attempt |
| `EMBRIX_QUERY_MAX_ROWS` | `500` | Maximum returned rows |
| `EMBRIX_INTROSPECTION_INCLUDE_COUNTS` | `false` | Run expensive table counts |
| `EMBRIX_INTROSPECTION_SAMPLE_ROWS` | `0` | Collect potentially sensitive samples |

Paths in `.env` are resolved relative to the process working directory. Absolute
paths are recommended when running as a service.

