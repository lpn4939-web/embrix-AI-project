"""Thin CLI over the same services exposed by the HTTP API."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from embrix.bootstrap import get_container


def _print_json(value: object) -> None:
    print(json.dumps(value, indent=2, default=str, ensure_ascii=False))


def main() -> None:
    known_commands = {"doctor", "schema", "ask", "serve"}
    argv = sys.argv[1:]
    if argv and argv[0] not in known_commands and not argv[0].startswith("-"):
        argv = ["ask", *argv]

    parser = argparse.ArgumentParser(prog="embrix")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("doctor", help="Check dependencies and runtime readiness")

    schema_parser = subparsers.add_parser("schema", help="Manage the schema snapshot")
    schema_subparsers = schema_parser.add_subparsers(dest="schema_command", required=True)
    schema_sync = schema_subparsers.add_parser("sync", help="Sync database schema and index")
    schema_sync.add_argument("--schema", action="append", dest="schemas")
    schema_sync.add_argument("--force-reindex", action="store_true")
    schema_subparsers.add_parser("status", help="Show snapshot status")
    schema_subparsers.add_parser("index", help="Rebuild the vector index")

    ask_parser = subparsers.add_parser("ask", help="Generate, validate, and execute SQL")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--top-k", type=int)
    ask_parser.add_argument("--no-execute", action="store_true")

    serve_parser = subparsers.add_parser("serve", help="Run the HTTP API")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)

    if args.command == "serve":
        try:
            import uvicorn
        except ImportError as exc:
            raise SystemExit("Install API dependencies with: pip install -e '.[api]'") from exc
        uvicorn.run("embrix.api.app:app", host=args.host, port=args.port)
        return

    container = get_container()
    if args.command == "doctor":
        checks = {
            "snapshot": container.repository.exists(),
            "database": container.database.healthcheck(),
            "llm": container.generator.healthcheck(),
            "embeddings": container.embedder.healthcheck(),
            "vector_index": container.vector_index.healthcheck(),
        }
        _print_json({"ready": all(checks.values()), "checks": checks})
    elif args.command == "schema" and args.schema_command == "sync":
        _print_json(
            asdict(
                container.schema_sync.sync(
                    target_schemas=args.schemas,
                    force_reindex=args.force_reindex,
                )
            )
        )
    elif args.command == "schema" and args.schema_command == "status":
        snapshot = container.repository.load()
        _print_json(
            {
                "version_hash": snapshot.version_hash,
                "last_synced_at": snapshot.last_synced_at,
                "table_count": len(snapshot.tables),
            }
        )
    elif args.command == "schema" and args.schema_command == "index":
        _print_json(container.retrieval.sync_index(force=True))
    elif args.command == "ask":
        _print_json(
            asdict(
                container.nl2sql.ask(
                    args.question,
                    top_k=args.top_k,
                    execute=not args.no_execute,
                )
            )
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
