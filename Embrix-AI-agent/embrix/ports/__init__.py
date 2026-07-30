"""Interfaces implemented by infrastructure adapters."""

from embrix.ports.database import Database
from embrix.ports.embeddings import Embedder
from embrix.ports.llm import SQLGenerator
from embrix.ports.schema_repository import SchemaRepository
from embrix.ports.vector_index import VectorDocument, VectorIndex, VectorMatch

__all__ = [
    "Database",
    "Embedder",
    "SQLGenerator",
    "SchemaRepository",
    "VectorDocument",
    "VectorIndex",
    "VectorMatch",
]

