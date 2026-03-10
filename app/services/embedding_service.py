"""
Módulo 3 — Servicio de Embeddings
Genera representaciones vectoriales densas de texto usando sentence-transformers.

Flujo:  texto(s) → SentenceTransformer → vector(es) normalizado(s)

El modelo se carga de forma lazy (en el primer uso) para no bloquear
el arranque de la aplicación si no se necesitan embeddings inmediatamente.
"""

import logging
from sentence_transformers import SentenceTransformer
from config import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Genera embeddings con sentence-transformers (bi-encoder)."""

    def __init__(self, model_name: str | None = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self._model: SentenceTransformer | None = None

    # ── Lazy loading ────────────────────────────────────

    @property
    def model(self) -> SentenceTransformer:
        """Carga el modelo en el primer acceso."""
        if self._model is None:
            logger.info(f"Cargando modelo de embeddings: {self.model_name} ...")
            self._model = SentenceTransformer(self.model_name)
            dim = self._model.get_sentence_embedding_dimension()
            logger.info(f"Modelo cargado — dimensión: {dim}")
        return self._model

    @property
    def dimension(self) -> int:
        """Dimensión del vector de salida."""
        return self.model.get_sentence_embedding_dimension()

    # ── API pública ─────────────────────────────────────

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Genera embeddings para una lista de textos.
        Usado durante la ingestión de documentos (offline).
        """
        if not texts:
            return []

        embeddings = self.model.encode(
            texts,
            normalize_embeddings=True,   # norma 1 → cosine = dot product
            show_progress_bar=len(texts) > 50,
            batch_size=32,
        )
        return embeddings.tolist()

    def embed_query(self, query: str) -> list[float]:
        """
        Genera embedding para una consulta individual.
        Usado durante la búsqueda (online, en tiempo real).
        """
        embedding = self.model.encode(
            query,
            normalize_embeddings=True,
        )
        return embedding.tolist()
