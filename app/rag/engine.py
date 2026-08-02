"""Retrieval engine: query the Chroma collection and build grounded context."""
from __future__ import annotations

from dataclasses import dataclass

import chromadb

from app.config import get_settings
from app.logging_config import get_logger
from app.rag.chroma_ef import ProviderEmbeddingFunction

log = get_logger(__name__)


@dataclass
class RetrievedChunk:
    text: str
    category: str
    score: float  # cosine similarity (1 = identical), higher is better


class RagEngine:
    """Thin retrieval wrapper around a persistent Chroma collection."""

    def __init__(self) -> None:
        settings = get_settings()
        self._settings = settings
        self._ef = ProviderEmbeddingFunction()
        client = chromadb.PersistentClient(path=settings.chroma_dir)
        try:
            self._collection = client.get_collection(
                name=settings.collection_name,
                embedding_function=self._ef,
            )
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                "Knowledge base not found. Run `python scripts/ingest_kb.py` first."
            ) from exc

    def retrieve(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        k = k or self._settings.retrieval_k
        # Embed the query with our provider and pass `query_embeddings` directly.
        # This avoids depending on Chroma's evolving embedding-function query
        # interface (newer versions call embed_query/embed_documents), keeping the
        # adapter compatible across Chroma releases.
        query_embedding = self._ef([query])
        res = self._collection.query(
            query_embeddings=query_embedding,
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]

        chunks: list[RetrievedChunk] = []
        for doc, meta, dist in zip(docs, metas, dists):
            chunks.append(
                RetrievedChunk(
                    text=doc,
                    category=(meta or {}).get("category", "unknown"),
                    score=1.0 - float(dist),  # cosine distance -> similarity
                )
            )
        log.info("Retrieved %d chunks for query (%.0f chars)", len(chunks), len(query))
        return chunks

    def build_context(self, query: str, k: int | None = None) -> tuple[str, list[RetrievedChunk]]:
        """Return a formatted context block and the chunks it was built from."""
        chunks = self.retrieve(query, k)
        if not chunks:
            return "", []
        lines = [f"- {c.text}" for c in chunks]
        context = "Hotel knowledge:\n" + "\n".join(lines)
        return context, chunks
