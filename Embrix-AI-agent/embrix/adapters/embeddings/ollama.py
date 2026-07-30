"""Ollama embedding adapter supporting current and legacy API shapes."""

from __future__ import annotations

import json
import urllib.error
import urllib.request


class OllamaEmbedder:
    def __init__(self, model: str, base_url: str, timeout_seconds: int = 30):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = json.dumps({"model": self.model, "input": texts}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/embed",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
            embeddings = body.get("embeddings")
            if embeddings:
                return embeddings
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise RuntimeError(f"Ollama embedding failed: {exc}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Ollama embedding failed: {exc}") from exc

        return [self._embed_legacy(text) for text in texts]

    def _embed_legacy(self, text: str) -> list[float]:
        payload = json.dumps({"model": self.model, "prompt": text}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))["embedding"]
        except Exception as exc:
            raise RuntimeError(f"Ollama embedding failed: {exc}") from exc

    def healthcheck(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=3):
                return True
        except Exception:
            return False

