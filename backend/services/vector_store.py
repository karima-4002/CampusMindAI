"""Persistent ChromaDB vector store for document chunk embeddings."""

from dataclasses import dataclass
from typing import Any

import chromadb

from backend.core.config import Settings, get_settings
from backend.core.logging_config import logger


@dataclass(frozen=True)
class VectorSearchResult:
    """Single retrieved chunk returned from semantic similarity search."""

    vector_id: str
    content: str
    metadata: dict[str, Any]
    similarity_score: float


class ChromaVectorStore:
    """Manages persistent storage and cosine similarity retrieval in ChromaDB."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = chromadb.PersistentClient(path=self.settings.CHROMA_PERSIST_DIR)
        self._collection = self._client.get_or_create_collection(
            name=self.settings.CHROMA_COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_chunks(
        self,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        """Insert or update chunk embeddings and metadata in ChromaDB."""
        if not ids:
            return
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        logger.debug("Upserted %d vectors into ChromaDB", len(ids))

    def query(self, query_embedding: list[float], top_k: int = 5) -> list[VectorSearchResult]:
        """Search for the top-k most similar chunks using cosine similarity."""
        total = self._collection.count()
        if total == 0:
            return []

        effective_k = min(top_k, total)
        raw = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=effective_k,
            include=["documents", "metadatas", "distances"],
        )

        ids = raw.get("ids", [[]])[0]
        docs = raw.get("documents", [[]])[0]
        metas = raw.get("metadatas", [[]])[0]
        distances = raw.get("distances", [[]])[0]

        results: list[VectorSearchResult] = []
        for vec_id, content, meta, dist in zip(ids, docs, metas, distances):
            # Chroma cosine distance = 1 - cosine_similarity
            similarity = max(0.0, min(1.0, 1.0 - float(dist)))
            results.append(
                VectorSearchResult(
                    vector_id=vec_id,
                    content=content,
                    metadata=meta or {},
                    similarity_score=round(similarity, 4),
                )
            )
        return results

    def delete_by_document_id(self, document_id: int) -> None:
        """Remove all vectors associated with a given PostgreSQL document_id."""
        self._collection.delete(where={"document_id": document_id})
        logger.info("Deleted vectors for document_id=%s from ChromaDB", document_id)

    def count(self) -> int:
        """Return total number of stored vectors."""
        return self._collection.count()
