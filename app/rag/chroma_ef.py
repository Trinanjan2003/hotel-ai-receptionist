"""Adapter exposing our EmbeddingProvider as a ChromaDB embedding function.

This lets the RAG layer stay backend-agnostic: Chroma calls `__call__`, we forward
to whichever embedding provider the factory selected (local or OpenAI).
"""
from __future__ import annotations

from app.providers.factory import get_embeddings


class ProviderEmbeddingFunction:
    # Chroma's interface: a callable taking `input` (list[str]) -> list[list[float]].
    def __init__(self) -> None:
        self._provider = get_embeddings()

    def __call__(self, input: list[str]) -> list[list[float]]:  # noqa: A002 (Chroma's name)
        return self._provider.embed(list(input))

    def name(self) -> str:
        # Chroma >=0.5 persists the EF name to detect mismatches.
        return self._provider.name
