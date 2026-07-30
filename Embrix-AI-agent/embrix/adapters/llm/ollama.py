"""Ollama SQL generation adapter."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from embrix.domain.results import GeneratedQuery

SQL_PROMPT = """You are an expert PostgreSQL query author.
Generate one read-only query answering the question using only the supplied schema.

Rules:
- Output one SELECT statement or read-only WITH statement.
- Schema-qualify every table.
- Use only tables and columns present in the schema context.
- Do not use INSERT, UPDATE, DELETE, DDL, transaction, or administrative statements.
- Add LIMIT {default_limit} unless the query returns one aggregate row.

Schema context:
{schema_context}

Question:
{question}
{correction}

Return only SQL inside a ```sql code block.
"""


class OllamaSQLGenerator:
    def __init__(
        self,
        model: str,
        base_url: str,
        timeout_seconds: int = 60,
        default_limit: int = 50,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.default_limit = default_limit

    def generate(
        self,
        question: str,
        schema_context: str,
        previous_error: str | None = None,
    ) -> GeneratedQuery:
        correction = ""
        if previous_error:
            correction = (
                "\nThe previous query failed database validation. Correct this exact error:\n"
                f"{previous_error}"
            )
        prompt = SQL_PROMPT.format(
            default_limit=self.default_limit,
            schema_context=schema_context,
            question=question,
            correction=correction,
        )
        payload = json.dumps(
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1},
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Ollama SQL generation failed: {exc}") from exc

        sql = self._extract_sql(body.get("response", ""))
        if not sql:
            raise RuntimeError("Ollama returned no SQL")
        return GeneratedQuery(sql=sql, provider="ollama", model=self.model)

    def healthcheck(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=3):
                return True
        except Exception:
            return False

    @staticmethod
    def _extract_sql(raw: str) -> str:
        cleaned = re.sub(r"<(?:think|thought)>.*?</(?:think|thought)>", "", raw, flags=re.S)
        fenced = re.search(r"```(?:sql)?\s*(.*?)\s*```", cleaned, flags=re.I | re.S)
        sql = (fenced.group(1) if fenced else cleaned).strip().rstrip(";")
        return f"{sql};" if sql else ""
