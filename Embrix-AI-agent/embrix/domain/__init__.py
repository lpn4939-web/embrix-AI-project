"""Provider-independent domain types."""

from embrix.domain.results import (
    AskResult,
    DriftResult,
    GeneratedQuery,
    QueryExecutionResult,
    RetrievalResult,
    ValidationResult,
)
from embrix.domain.schema import ColumnMetadata, ForeignKey, SchemaSnapshot, TableMetadata

__all__ = [
    "AskResult",
    "ColumnMetadata",
    "DriftResult",
    "ForeignKey",
    "GeneratedQuery",
    "QueryExecutionResult",
    "RetrievalResult",
    "SchemaSnapshot",
    "TableMetadata",
    "ValidationResult",
]

