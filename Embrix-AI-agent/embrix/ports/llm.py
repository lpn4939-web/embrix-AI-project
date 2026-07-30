from __future__ import annotations

from typing import Protocol

from embrix.domain.results import GeneratedQuery


class SQLGenerator(Protocol):
    def generate(
        self,
        question: str,
        schema_context: str,
        previous_error: str | None = None,
    ) -> GeneratedQuery: ...

    def healthcheck(self) -> bool: ...

