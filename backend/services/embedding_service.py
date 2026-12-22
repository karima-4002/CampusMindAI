"""Configurable embedding service supporting local ONNX MiniLM and Gemini embeddings."""

from typing import Protocol

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from google import genai

from backend.core.config import Settings, get_settings
from backend.core.logging_config import logger


class EmbeddingBackend(Protocol):
    """Protocol for embedding backends."""

    model_name: str

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class LocalONNXEmbeddingBackend:
    """Runs all-MiniLM-L6-v2 locally via ONNX Runtime (384-dim dense vectors)."""

    model_name = "all-MiniLM-L6-v2-onnx"

    def __init__(self) -> None:
        self._ef = ONNXMiniLM_L6_V2()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = self._ef(texts)
        return [[float(v) for v in vec] for vec in vectors]


class GeminiEmbeddingBackend:
    """Generates embeddings using the Google Gemini API."""

    def __init__(self, api_key: str, model_name: str) -> None:
        if not api_key or api_key.startswith("your_"):
            raise RuntimeError("GEMINI_API_KEY is required when EMBEDDING_PROVIDER=gemini.")
        self.model_name = model_name
        self._client = genai.Client(api_key=api_key)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        embeddings: list[list[float]] = []
        batch_size = 50
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            response = self._client.models.embed_content(
                model=self.model_name,
                contents=batch,
            )
            for item in response.embeddings:
                embeddings.append([float(v) for v in item.values])
        return embeddings


class EmbeddingService:
    """Facade selecting and caching the configured embedding backend."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._backend: EmbeddingBackend | None = None

    def _get_backend(self) -> EmbeddingBackend:
        if self._backend is not None:
            return self._backend

        if self.settings.EMBEDDING_PROVIDER == "gemini":
            logger.info(
                "Initializing Gemini embedding backend (%s)",
                self.settings.GEMINI_EMBEDDING_MODEL,
            )
            self._backend = GeminiEmbeddingBackend(
                api_key=self.settings.GEMINI_API_KEY,
                model_name=self.settings.GEMINI_EMBEDDING_MODEL,
            )
        else:
            logger.info("Initializing local ONNX all-MiniLM-L6-v2 embedding backend")
            self._backend = LocalONNXEmbeddingBackend()
        return self._backend

    @property
    def model_name(self) -> str:
        return self._get_backend().model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of document chunk texts."""
        return self._get_backend().embed_texts(texts)

    def embed_query(self, query: str) -> list[float]:
        """Embed a single user search query."""
        vectors = self._get_backend().embed_texts([query])
        if not vectors:
            raise RuntimeError("Embedding backend returned an empty vector for query.")
        return vectors[0]
